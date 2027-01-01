package dev.skyforge.ai.arms;

import com.mojang.serialization.Codec;
import dev.skyforge.ai.gear.Steam;
import dev.skyforge.ai.mixin.WeaponCalls;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.suit.Weapon;
import dev.skyforge.weapon.Weapons;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.Supplier;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MobCategory;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * What the blasters do. All of it is decided here, on the server: which one is out, what it costs, what it hits. Which one is out is written on the chest piece, so it is
 * saved and everyone nearby can see it. They take the place of the Pulse Blast, in every suit that has one.
 */
public final class Guns {
   private static final String KEPT = "skyforge_blaster";
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "skyforge");
   /** The blaster in the low four bits, and above it a number that goes round each time the wearer looks it over. */
   private static final Supplier<DataComponentType<Integer>> OUT = PARTS.register("blaster",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());
   private static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(Registries.ENTITY_TYPE, "skyforge");
   public static final Supplier<EntityType<PlasmaBall>> PLASMA = ENTITIES.register("plasma_ball", () -> EntityType.Builder.<PlasmaBall>of(PlasmaBall::new, MobCategory.MISC)
      .sized(0.5F, 0.5F).clientTrackingRange(8).updateInterval(2).noSave().noSummon().build("skyforge:plasma_ball"));
   /** Shots of a burst still to come: how many, ticks to the next, and how strong. */
   private static final Map<UUID, int[]> COMING = new HashMap<>();

   private Guns() {
   }

   public static void register(IEventBus bus) {
      PARTS.register(bus);
      ENTITIES.register(bus);
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && p.tickCount % 5 == 0) {
            write(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> COMING.remove(e.getEntity().getUUID()));
   }

   private static int state(LivingEntity e) {
      return SuitHelper.active(e) == null ? 0 : SuitHelper.socket(e).getOrDefault(OUT.get(), 0);
   }

   /** The one that is out right now. The palm, whenever another weapon has the arm. */
   public static Gun of(LivingEntity e) {
      return Gun.values()[Math.min(state(e) & 15, Gun.values().length - 1)];
   }

   public static int looks(LivingEntity e) {
      return state(e) >> 4 & 7;
   }

   private static CompoundTag kept(ServerPlayer p) {
      return p.getPersistentData().getCompound(Player.PERSISTED_NBT_TAG);
   }

   public static String pick(ServerPlayer p, String what, int n) {
      CompoundTag kept = kept(p);
      int now = kept.getInt(KEPT), all = Gun.values().length;
      if (what.equals("look")) {
         now = now & 15 | (now + 16 & 7 << 4);
      } else if (n < all) {
         Suit suit = SuitHelper.active(p);
         int pulse = suit == null ? -1 : suit.weapons.indexOf(Weapon.PULSE);
         if (pulse < 0) {
            PowerSystem.message(p, suit == null ? "Put a suit on first." : "This suit has no blaster.");
            return "";
         }
         PowerSystem.data(p).weaponIndex = pulse;                          // another weapon had the arm
         now = now & ~15 | (n < 0 ? ((now & 15) + 1) % all : n);      // -1: the next one
      }
      kept.putInt(KEPT, now);
      p.getPersistentData().put(Player.PERSISTED_NBT_TAG, kept);
      COMING.remove(p.getUUID());
      write(p);
      return "";
   }

   public static Gun chosen(ServerPlayer p) {
      return Gun.values()[Math.min(kept(p).getInt(KEPT) & 15, Gun.values().length - 1)];
   }

   private static boolean free(ServerPlayer p, SuitData d, Suit suit) {
      return SuitHelper.hasWeapons(p) && d.form == NanoForm.NONE && WeaponCalls.ai$selected(d, suit) == Weapon.PULSE;
   }

   private static void write(ServerPlayer p) {
      Suit suit = SuitHelper.active(p);
      ItemStack chest = suit == null ? ItemStack.EMPTY : SuitHelper.socket(p);
      if (chest.isEmpty()) {
         return;
      }
      int kept = kept(p).getInt(KEPT), want = free(p, PowerSystem.data(p), suit) ? kept : kept & 7 << 4;
      if (chest.getOrDefault(OUT.get(), 0) != want) {
         chest.set(OUT.get(), want);
      }
   }

   /** The blaster that will answer the trigger, or null if something else has it. */
   public static Gun ready(ServerPlayer p, SuitData d, Suit suit) {
      Gun g = suit == null ? Gun.PALM : chosen(p);
      return g == Gun.PALM || !free(p, d, suit) ? null : g;
   }

   /** The trigger was let go. True if this was ours to deal with. */
   public static boolean release(ServerPlayer p, SuitData d, Suit suit) {
      Gun g = ready(p, d, suit);
      if (g == null) {
         return false;
      }
      if (g.steady() || d.pulseCooldown > 0 || d.overheated || COMING.containsKey(p.getUUID())) {
         return true;
      }
      float charge = Math.min(1, d.chargeTicks / 30F);
      int cap = SuitHelper.capacity(p, suit), level = Math.min(3, (int)(charge * 3.01F));
      if (!d.spend(suit, switch (g) {
         case PRECISION -> 50 + 90 * charge;
         case PLASMA -> 90 + 170 * charge;
         case PARTICLE -> 80 + 300 * charge;
         default -> 70 + 60 * charge;
      }, cap)) {
         PowerSystem.message(p, "Not enough power");
         return true;
      }
      int rgb = WeaponCalls.ai$color(suit);
      Vec3 from = muzzle(p), look = p.getViewVector(1);
      switch (g) {
         case PRECISION -> {
            HitResult hit = WeaponCalls.ai$beam(p, 96, WeaponCalls.ai$boost(p, 7 + 14 * charge), 0, from, rgb, g.mark(level), 0);
            throwBack(hit, look, 0.25F);
            Steam.boil(p, from, hit.getLocation(), 0);
            done(p, d, 6 + 7 * charge, 9, 1.0F, 1.95F - 0.3F * charge);
         }
         case PLASMA -> {
            p.level().addFreshEntity(new PlasmaBall(p, from, aim(p).subtract(from).normalize(), WeaponCalls.ai$boost(p, 9 + 14 * charge), charge, rgb));
            PowerSystem.broadcast(p, new BeamPayload(from, from.add(look.scale(0.5)), rgb, g.mark(0), false));
            done(p, d, 12 + 14 * charge, 20, 1.3F, 0.62F);
         }
         case PARTICLE -> {
            through(p, from, look, WeaponCalls.ai$boost(p, 6 + 24 * charge), rgb, g.mark(level));
            done(p, d, 10 + 22 * charge, 26, 1.5F, 0.5F + 0.15F * (1 - charge));
         }
         default -> {
            COMING.put(p.getUUID(), new int[]{3, 0, level});
            d.pulseCooldown = 18;
         }
      }
      return true;
   }

   private static void done(ServerPlayer p, SuitData d, float heat, int wait, float loud, float pitch) {
      d.heat += heat;
      d.pulseCooldown = wait;
      PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), loud, pitch);
   }

   /** Every tick while the suit is on, before its own weapons get their turn. */
   public static void tick(ServerPlayer p, SuitData d, Suit suit) {
      int[] burst = COMING.get(p.getUUID());
      Gun g = ready(p, d, suit);
      if (burst != null && (g != Gun.BURST || d.overheated)) {
         COMING.remove(p.getUUID());
         burst = null;
      }
      if (burst != null && burst[1]-- <= 0) {
         burst[1] = 2;
         Vec3 from = muzzle(p);
         HitResult hit = hit(p, 52, 4.5F + 1.5F * burst[2], from, WeaponCalls.ai$color(suit), Gun.BURST.mark(0), 0.008);
         throwBack(hit, p.getViewVector(1), 0.1F);
         Steam.boil(p, from, hit.getLocation(), 0);
         d.heat += 4.5F;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.9F, 1.35F + 0.14F * (3 - burst[0]));
         if (--burst[0] == 0) {
            COMING.remove(p.getUUID());
         }
      }
      if (g == null || !d.firing || d.overheated || !g.steady()) {
         return;
      }
      int held = d.chargeTicks, cap = SuitHelper.capacity(p, suit);
      if (g == Gun.RAPID && held >= 3 && held % 3 == 0 && d.spend(suit, 13, cap)) {
         Vec3 from = muzzle(p);
         HitResult hit = hit(p, 48, 3.6F, from, WeaponCalls.ai$color(suit), g.mark(0), 0.014);
         if (held % 9 == 0) {
            Steam.boil(p, from, hit.getLocation(), 0);
         }
         d.heat += 2.5F;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.55F, 1.75F + (held / 3 % 3) * 0.06F);
      } else if (g == Gun.BEAM && held >= 7 && d.spend(suit, 7, cap)) {
         Vec3 from = muzzle(p);
         HitResult hit = hit(p, 40, held % 4 == 0 ? 4 : 0, from, WeaponCalls.ai$color(suit), g.mark(0), 0);
         if (held % 10 == 0) {
            Steam.boil(p, from, hit.getLocation(), 0);
         }
         d.heat += 1.15F;
         if (held % 5 == 2) {
            PowerSystem.sound(p, ModContent.BEAM.get(), 0.75F, 0.85F + 0.25F * Math.min(1, held / 60F));
         }
      }
   }

   private static Vec3 muzzle(ServerPlayer p) {
      return WeaponCalls.ai$muzzle(p, SuitHelper.leftHanded(p) ? -0.35 : 0.35, 0.3);
   }

   /** A quick shot: the pause mobs get after a blow would swallow most of them. */
   private static HitResult hit(ServerPlayer p, double range, float damage, Vec3 from, int rgb, float mark, double spread) {
      HitResult hit = WeaponCalls.ai$beam(p, range, 0, 0, from, rgb, mark, spread);
      if (damage > 0 && hit instanceof EntityHitResult e) {
         e.getEntity().invulnerableTime = 0;
         e.getEntity().hurt(p.damageSources().playerAttack(p), WeaponCalls.ai$boost(p, damage));
      }
      return hit;
   }

   /** What the crosshair is on. */
   private static Vec3 aim(ServerPlayer p) {
      Vec3 eye = p.getEyePosition(), to = eye.add(p.getViewVector(1).scale(64));
      HitResult block = p.level().clip(new ClipContext(eye, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
      EntityHitResult body = net.minecraft.world.entity.projectile.ProjectileUtil.getEntityHitResult(p.level(), p, eye, block.getLocation(), new AABB(eye, block.getLocation()).inflate(1), e -> Weapons.isTarget(p, e), 0.3F);
      return body == null ? block.getLocation() : body.getEntity().getBoundingBox().getCenter();
   }

   /** Straight through everything alive, up to the first wall. */
   private static void through(ServerPlayer p, Vec3 from, Vec3 look, float damage, int rgb, float mark) {
      Vec3 eye = p.getEyePosition(), to = eye.add(look.scale(72));
      HitResult wall = p.level().clip(new ClipContext(eye, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
      Vec3 end = wall.getLocation();
      for (Entity e : p.level().getEntities(p, new AABB(eye, end).inflate(1), k -> Weapons.isTarget(p, k))) {
         if (e.getBoundingBox().inflate(0.35).clip(eye, end).isPresent() || e.getBoundingBox().inflate(0.35).contains(eye)) {
            e.hurt(p.damageSources().playerAttack(p), damage);
            throwBack(e, look, 0.6F);
            Vec3 at = e.getBoundingBox().getCenter();
            p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 8, 0.3, 0.4, 0.3, 0.2);
         }
      }
      Steam.boil(p, from, end, 2);
      PowerSystem.broadcast(p, new BeamPayload(from, end, rgb, mark, wall.getType() != HitResult.Type.MISS));
   }

   private static void throwBack(HitResult hit, Vec3 way, float power) {
      if (hit instanceof EntityHitResult e) {
         throwBack(e.getEntity(), way, power);
      }
   }

   static void throwBack(Entity e, Vec3 way, float power) {
      if (!(e instanceof LivingEntity l)) {
         return;
      }
      double give = 1 - l.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE), flat = Math.max(1.0E-3, way.horizontalDistance());
      if (give > 0) {
         Vec3 now = e.getDeltaMovement();
         e.setDeltaMovement(now.x * 0.5 + way.x / flat * power * give, Math.max(now.y, 0.25 * power * give), now.z * 0.5 + way.z / flat * power * give);
         e.hurtMarked = e.hasImpulse = true;
      }
   }
}
