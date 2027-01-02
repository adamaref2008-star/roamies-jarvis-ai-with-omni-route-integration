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
 * saved and everyone nearby can see it. Only a nano suit has them: its arm is what
 * they are made of. Every other suit keeps the plain palm blaster.
 */
public final class Guns {
   private static final String KEPT = "skyforge_blaster";
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "skyforge");
   /** Low to high: what is out (4 bits), how often it was looked over (3), the blaster itself (3), what that turns into (3), and the shoulder weapon (3). */
   private static final Supplier<DataComponentType<Integer>> OUT = PARTS.register("blaster",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());
   private static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(Registries.ENTITY_TYPE, "skyforge");
   public static final Supplier<EntityType<PlasmaBall>> PLASMA = ENTITIES.register("plasma_ball", () -> EntityType.Builder.<PlasmaBall>of(PlasmaBall::new, MobCategory.MISC)
      .sized(0.5F, 0.5F).clientTrackingRange(8).updateInterval(2).noSave().noSummon().build("skyforge:plasma_ball"));
   /** Shots of a burst still to come: how many, ticks to the next, and how strong. */
   private static final Map<UUID, int[]> COMING = new HashMap<>();
   /** The parts the weapons are made of, three bits for each slot. */
   private static final Supplier<DataComponentType<Integer>> MADE = PARTS.register("blaster_parts",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());
   private static final String KEPT_PARTS = "skyforge_blaster_parts";
   /** Left over from the last tick of filling, and whether the second cell is the next one. */
   private static final Map<UUID, float[]> FILL = new HashMap<>();

   private Guns() {
   }

   public static void register(IEventBus bus) {
      PARTS.register(bus);
      ENTITIES.register(bus);
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            if (p.tickCount % 5 == 0) {
               write(p);
            }
            PowerSystem.data(p).form = NanoForm.NONE;                   // the shapes from before these weapons are gone
            Shoulder.tick(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         UUID who = e.getEntity().getUUID();
         COMING.remove(who);
         FILL.remove(who);
         Blades.forget(who);
         Aim.forget(who);
         Shoulder.forget(e.getEntity().getUUID());
      });
      Blades.register();
   }

   private static int state(LivingEntity e) {
      return SuitHelper.active(e) == null ? 0 : SuitHelper.socket(e).getOrDefault(OUT.get(), 0);
   }

   /** The one that is out right now. The palm, whenever another weapon has the arm. */
   public static Gun of(LivingEntity e) {
      return Gun.values()[Math.min(state(e) & 15, Gun.values().length - 1)];
   }

   /** The blaster itself, whatever it has turned into. */
   public static Gun base(LivingEntity e) {
      Gun out = of(e);
      return out.form() ? Gun.values()[Math.min(state(e) >> 7 & 7, Gun.OWN - 1)] : out;
   }

   /** What it turns into when told to. */
   public static Gun into(LivingEntity e) {
      return turned(state(e));
   }

   private static Gun turned(int state) {
      return Gun.values()[Gun.OWN + Math.min(state >> 10 & 7, Gun.FORMS - 1)];
   }

   public static int shoulder(LivingEntity e) {
      return Math.min(state(e) >> 13 & 7, Shoulder.Kind.values().length - 1);
   }

   /** The parts chosen, whatever is out. */
   public static int parts(LivingEntity e) {
      return SuitHelper.active(e) == null ? 0 : SuitHelper.socket(e).getOrDefault(MADE.get(), 0);
   }

   /** What is out, with its parts on. */
   public static Parts.Build build(LivingEntity e) {
      return new Parts.Build(of(e), parts(e));
   }

   public static int looks(LivingEntity e) {
      return state(e) >> 4 & 7;
   }

   private static CompoundTag kept(ServerPlayer p) {
      return p.getPersistentData().getCompound(Player.PERSISTED_NBT_TAG);
   }

   public static String pick(ServerPlayer p, String what, int n) {
      if (SuitHelper.active(p) instanceof Suit worn && !worn.nano()) {
         PowerSystem.message(p, "Only a nano suit can grow these weapons");
         return "";
      }
      CompoundTag kept = kept(p);
      int now = kept.getInt(KEPT), all = Gun.values().length;
      if (what.equals("part")) {                                            // the slot in the eights, the part in the ones
         if (n >= 0 && n >> 3 < Parts.Slot.values().length && (n & 7) < Parts.Slot.values()[n >> 3].all().size()) {
            kept.putInt(KEPT_PARTS, Parts.Slot.values()[n >> 3].all().get(n & 7).into(kept.getInt(KEPT_PARTS)));
            now = now & ~(7 << 4) | (now + 16 & 7 << 4);                    // the arm comes up to show it
         }
      } else if (what.equals("look")) {
         now = now & ~(7 << 4) | (now + 16 & 7 << 4);
      } else if (what.equals("shoulder")) {
         now = now & ~(7 << 13) | Math.floorMod(n, Shoulder.Kind.values().length) << 13;
      } else if (n < all) {
         Suit suit = SuitHelper.active(p);
         int pulse = suit == null ? -1 : suit.weapons.indexOf(Weapon.PULSE);
         if (pulse < 0) {
            PowerSystem.message(p, suit == null ? "Put a suit on first." : "This suit has no blaster.");
            return "";
         }
         PowerSystem.data(p).weaponIndex = pulse;                          // another weapon had the arm
         int out = Math.min(now & 15, all - 1), base = out < Gun.OWN ? out : Math.min(now >> 7 & 7, Gun.OWN - 1);
         if (what.equals("cycle")) {                                        // the bare blaster, then every form in turn
            out = out < Gun.OWN ? Gun.OWN : out + 1 < all ? out + 1 : base;
            if (out >= Gun.OWN) {
               now = now & ~(7 << 10) | out - Gun.OWN << 10;
            }
         } else if (what.equals("turn")) {                                         // -1: there and back; otherwise which form, and into it
            if (n >= 0 && n < Gun.FORMS) {
               now = now & ~(7 << 10) | n << 10;
            }
            out = n < 0 && out >= Gun.OWN ? base : turned(now).ordinal();
         } else if (n >= Gun.OWN) {                                         // a form asked for by name
            now = now & ~(7 << 10) | n - Gun.OWN << 10;
            out = n;
         } else {
            out = base = n < 0 ? (base + 1) % Gun.OWN : n;                 // -1: the next one
         }
         now = now & ~(15 | 7 << 7) | out | base << 7;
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
      return suit.nano() && SuitHelper.hasWeapons(p) && WeaponCalls.ai$selected(d, suit) == Weapon.PULSE;
   }

   private static void write(ServerPlayer p) {
      Suit suit = SuitHelper.active(p);
      ItemStack chest = suit == null ? ItemStack.EMPTY : SuitHelper.socket(p);
      if (chest.isEmpty()) {
         return;
      }
      int kept = kept(p).getInt(KEPT), want = !suit.nano() ? 0 : free(p, PowerSystem.data(p), suit) ? kept : kept & ~15;
      if (chest.getOrDefault(OUT.get(), 0) != want) {
         chest.set(OUT.get(), want);
      }
      int made = suit.nano() ? kept(p).getInt(KEPT_PARTS) : 0;
      if (chest.getOrDefault(MADE.get(), 0) != made) {
         chest.set(MADE.get(), made);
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
      Parts.Build b = new Parts.Build(g, parts(p));
      if (!d.spend(suit, b.cost() * switch (g) {
         case PRECISION -> 50 + 90 * charge;
         case PLASMA -> 90 + 170 * charge;
         case PARTICLE -> 80 + 300 * charge;
         case CANNON -> 130 + 270 * charge;
         case BOW -> 45 + 110 * charge;
         default -> 70 + 60 * charge;
      }, cap)) {
         PowerSystem.message(p, "Not enough power");
         return true;
      }
      if (b.spits(p.getRandom())) {
         spit(p, d, b);
         return true;
      }
      int rgb = Fires.gun(p, WeaponCalls.ai$color(suit));
      Vec3 from = muzzle(p), look = p.getViewVector(1);
      switch (g) {
         case PRECISION -> {
            HitResult hit = one(p, b, 96, 7 + 14 * charge, from, g.mark(level), 0, 0.25F);
            Steam.boil(p, from, hit.getLocation(), 0);
            done(p, d, b, 6 + 7 * charge, 9, 1.0F, 1.95F - 0.3F * charge);
         }
         case PLASMA -> {
            Vec3 way = Aim.with(p, b, 48, 0, () -> aim(p)).subtract(from).normalize();
            PlasmaBall ball = new PlasmaBall(p, from, way, WeaponCalls.ai$boost(p, (9 + 14 * charge) * b.roll(p.getRandom())), charge, rgb);
            ball.setDeltaMovement(way.scale(1.5 * b.reach()));
            p.level().addFreshEntity(ball);
            PowerSystem.broadcast(p, new BeamPayload(from, from.add(look.scale(0.5)), rgb, g.mark(0), false));
            done(p, d, b, 12 + 14 * charge, 20, 1.3F, 0.62F);
         }
         case PARTICLE -> {
            float hurt = WeaponCalls.ai$boost(p, (6 + 24 * charge) * b.roll(p.getRandom()));
            Aim.with(p, b, 72, 0, () -> through(p, from, p.getViewVector(1), hurt, rgb, g.mark(level), b));
            done(p, d, b, 10 + 22 * charge, 26, 1.5F, 0.5F + 0.15F * (1 - charge));
         }
         case CANNON -> {
            HitResult hit = one(p, b, 64, 12 + 24 * charge, from, g.mark(level), 0, 0.9F + 0.7F * charge);
            Steam.boil(p, from, hit.getLocation(), 2);
            if (hit.getType() != HitResult.Type.MISS) {
               Vec3 at = hit.getLocation();
               Entity struck = hit instanceof EntityHitResult e ? e.getEntity() : null;
               for (LivingEntity near : p.serverLevel().getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 6, 5, 6), k -> k != struck && Weapons.isTarget(p, k))) {
                  near.hurt(p.damageSources().playerAttack(p), WeaponCalls.ai$boost(p, (5 + 9 * charge) * b.hurt()));
                  throwBack(near, near.position().subtract(at), 0.7F);
               }
            }
            // back arms that are out take hold of it
            done(p, d, b, (16 + 20 * charge) * (dev.skyforge.ai.gear.Stance.arms(p) ? 0.65F : 1), dev.skyforge.ai.gear.Stance.arms(p) ? 24 : 32, 1.6F, 0.42F + 0.12F * (1 - charge));
         }
         case BOW -> {
            HitResult hit = one(p, b, 80, 6 + 16 * charge, from, g.mark(level), 0, 0.3F);
            Steam.boil(p, from, hit.getLocation(), 0);
            if (level == 3) {
               int more = 2;
               Entity had = hit instanceof EntityHitResult e ? e.getEntity() : null;
               for (LivingEntity e : p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().expandTowards(look.scale(30)).inflate(8), k -> k != had && Weapons.isTarget(p, k))) {
                  Vec3 to = e.getBoundingBox().getCenter();
                  if (more > 0 && to.subtract(p.getEyePosition()).normalize().dot(look) > 0.85 && p.hasLineOfSight(e)) {
                     more--;
                     e.invulnerableTime = 0;
                     e.hurt(p.damageSources().playerAttack(p), WeaponCalls.ai$boost(p, 10 * b.hurt()));
                     PowerSystem.broadcast(p, new BeamPayload(from, to, rgb, g.mark(0), true));
                  }
               }
            }
            done(p, d, b, 4 + 7 * charge, 8, 0.9F, 2F - 0.25F * charge);
         }
         default -> {
            COMING.put(p.getUUID(), new int[]{3, 0, level});
            d.pulseCooldown = Math.round(18 * b.wait_());
         }
      }
      return true;
   }

   private static void done(ServerPlayer p, SuitData d, Parts.Build b, float heat, int wait, float loud, float pitch) {
      d.heat += heat * b.heat();
      d.pulseCooldown = Math.round(wait * b.wait_());
      if (b.has(Parts.TWIN)) {                                              // the second cell has been waiting all this time
         float[] f = FILL.computeIfAbsent(p.getUUID(), k -> new float[2]);
         f[1] = 1 - f[1];
         if (f[1] == 1) {
            d.pulseCooldown = 2;
         }
      }
      PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), loud, pitch);
   }

   /** An unstable core now and then only coughs: no shot, a puff of heat, and a moment to settle. */
   private static void spit(ServerPlayer p, SuitData d, Parts.Build b) {
      Vec3 at = muzzle(p).add(p.getViewVector(1).scale(0.6));
      p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 10, 0.1, 0.1, 0.1, 0.25);
      p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.SMOKE, at.x, at.y, at.z, 6, 0.08, 0.08, 0.08, 0.02);
      PowerSystem.sound(p, net.minecraft.sounds.SoundEvents.FIRE_EXTINGUISH, 0.5F, 1.6F);
      d.heat += 9 * b.heat();
      d.pulseCooldown = 12;
   }

   /** One shot, with everything the parts do to it. */
   private static HitResult one(ServerPlayer p, Parts.Build b, double range, float damage, Vec3 from, float mark, double spread, float push) {
      Suit suit = SuitHelper.active(p);
      int rgb = Fires.gun(p, WeaponCalls.ai$color(suit));
      float hurt = damage * b.roll(p.getRandom());
      double far = range * b.reach(), wide = spread * b.spread();
      HitResult hit = Aim.with(p, b, far, 0, () -> hit(p, far, hurt, from, rgb, mark, wide));
      if (push > 0) {
         throwBack(hit, p.getViewVector(1), push * (b.has(Parts.SHOCK) ? 2.2F : 1));
      } else if (b.has(Parts.SHOCK) && damage > 0) {
         throwBack(hit, p.getViewVector(1), 0.3F);
      }
      if (b.has(Parts.SPLIT)) {
         for (float side : new float[]{-5, 5}) {
            Aim.with(p, b, far, side, () -> hit(p, far, hurt * 0.4F, from, rgb, 0.03F, wide));
         }
      }
      spread(p, b, hit, hurt, rgb);
      return hit;
   }

   /** What the muzzle adds where the shot arrives. */
   private static void spread(ServerPlayer p, Parts.Build b, HitResult hit, float hurt, int rgb) {
      if (hurt > 0 && hit.getType() != HitResult.Type.MISS) {
         Entity struck = hit instanceof EntityHitResult e ? e.getEntity() : null;
         spread(p, b, struck, struck == null ? hit.getLocation() : struck.getBoundingBox().getCenter(), hurt, rgb);
      }
   }

   static void spread(ServerPlayer p, Parts.Build b, Entity struck, Vec3 at, float hurt, int rgb) {
      if (b.has(Parts.ARC)) {
         LivingEntity next = null;
         double near = 36;
         for (LivingEntity e : p.serverLevel().getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 12, 8, 12), k -> k != struck && Weapons.isTarget(p, k))) {
            double far = e.getBoundingBox().getCenter().distanceToSqr(at);
            if (far < near) {
               near = far;
               next = e;
            }
         }
         if (next != null) {
            next.invulnerableTime = 0;
            next.hurt(p.damageSources().playerAttack(p), WeaponCalls.ai$boost(p, hurt * 0.5F));
            PowerSystem.broadcast(p, new BeamPayload(at, next.getBoundingBox().getCenter(), rgb, Gun.JUMP, true));
         }
      } else if (b.has(Parts.GRAVITON)) {
         float pull = b.gun().steady() ? 0.16F : 0.75F;
         for (LivingEntity e : p.serverLevel().getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 11, 7, 11), k -> k != struck && Weapons.isTarget(p, k))) {
            Vec3 to = at.subtract(e.getBoundingBox().getCenter());
            double far = to.length(), give = 1 - e.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
            if (far > 0.8 && far < 6 && give > 0) {
               e.setDeltaMovement(e.getDeltaMovement().scale(0.6).add(to.scale(pull * give / far)).add(0, 0.12 * pull, 0));
               e.hurtMarked = e.hasImpulse = true;
            }
         }
         if (!b.gun().steady() || p.tickCount % 8 == 0) {
            p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.REVERSE_PORTAL, at.x, at.y, at.z, 24, 0.1, 0.1, 0.1, 0.35);
         }
      }
   }

   /** Every tick while the suit is on, before its own weapons get their turn. */
   public static void tick(ServerPlayer p, SuitData d, Suit suit) {
      int[] burst = COMING.get(p.getUUID());
      Gun g = ready(p, d, suit);
      Parts.Build b = new Parts.Build(g == null ? Gun.PALM : g, parts(p));
      if (g != null && !g.steady()) {
         if (d.firing) {                                                    // the cell decides how fast it fills
            float[] f = FILL.computeIfAbsent(p.getUUID(), k -> new float[2]);
            f[0] += b.fill() - 1;
            int whole = (int)f[0];
            f[0] -= whole;
            d.chargeTicks = Math.max(0, d.chargeTicks + whole);
         } else if (b.has(Parts.OPEN)) {
            d.heat = Math.max(0, d.heat - 0.5F);
         }
      } else if (g != null && !d.firing && b.has(Parts.OPEN)) {
         d.heat = Math.max(0, d.heat - 0.5F);
      }
      if (burst != null && (g != Gun.BURST || d.overheated)) {
         COMING.remove(p.getUUID());
         burst = null;
      }
      if (burst != null && burst[1]-- <= 0) {
         burst[1] = 2;
         Vec3 from = muzzle(p);
         HitResult hit = one(p, b, 52, 4.5F + 1.5F * burst[2], from, Gun.BURST.mark(0), 0.008, 0.1F);
         Steam.boil(p, from, hit.getLocation(), 0);
         d.heat += 4.5F * b.heat();
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.9F, 1.35F + 0.14F * (3 - burst[0]));
         if (--burst[0] == 0) {
            COMING.remove(p.getUUID());
         }
      }
      if (g == null || !d.firing || d.overheated || !g.steady()) {
         return;
      }
      int held = d.chargeTicks, cap = SuitHelper.capacity(p, suit);
      float cost = b.cost(), warm = b.heat();
      if (g == Gun.RAPID && held >= 3 && held % 3 == 0 && d.spend(suit, 13 * cost, cap)) {
         Vec3 from = muzzle(p);
         HitResult hit = one(p, b, 48, 3.6F, from, g.mark(0), 0.014, 0);
         if (held % 9 == 0) {
            Steam.boil(p, from, hit.getLocation(), 0);
         }
         d.heat += 2.5F * warm;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.55F, 1.75F + (held / 3 % 3) * 0.06F);
      } else if (g == Gun.DUAL && held >= 4 && held % 5 == 0 && d.spend(suit, 21 * cost, cap)) {
         float side = (held / 5 & 1) == 0 != SuitHelper.leftHanded(p) ? 0.35F : -0.35F;
         Vec3 from = WeaponCalls.ai$muzzle(p, side, 0.3);
         one(p, b, 48, 5, from, g.mark(0), 0.007, 0.1F);
         d.heat += 3.2F * warm;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.75F, side > 0 ? 1.5F : 1.62F);
      } else if (g == Gun.BARRELS && held % SPIN >= 14 && held % SPIN < 66 && held % 2 == 0 && d.spend(suit, 12 * cost, cap)) {
         Vec3 from = muzzle(p);
         HitResult hit = one(p, b, 46, 3, from, g.mark(0), 0.022, 0);
         if (held % 8 == 0) {
            Steam.boil(p, from, hit.getLocation(), 0);
         }
         d.heat += 1.5F * warm;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.5F, 1.25F + (held / 2 % 3) * 0.05F);
      } else if (g == Gun.FLOAT && held >= 6 && held % 4 == 0 && d.spend(suit, 18 * cost, cap)) {
         one(p, b, 56, 4.2F, hover(p, held / 4 % 3, 1), g.mark(0), 0.004, 0);
         d.heat += 2.4F * warm;
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.6F, 1.55F + held / 4 % 3 * 0.12F);
      } else if (g == Gun.BEAM && held >= 7 && d.spend(suit, 7 * cost, cap)) {
         Vec3 from = muzzle(p);
         HitResult hit = one(p, b, 40, held % 4 == 0 ? 4 : 0, from, g.mark(0), 0, 0);
         if (held % 10 == 0) {
            Steam.boil(p, from, hit.getLocation(), 0);
         }
         d.heat += 1.15F * warm;
         if (held % 5 == 2) {
            PowerSystem.sound(p, ModContent.BEAM.get(), 0.75F, 0.85F + 0.25F * Math.min(1, held / 60F));
         }
      }
   }

   /** How long the rotary barrels take for one round: spinning up, firing, cooling. */
   public static final int SPIN = 90;

   /** Where each of the three floating guns waits when it has something to shoot at: right, left and above. */
   public static Vec3 hover(LivingEntity e, int which, float partial) {
      Vec3 right = Vec3.directionFromRotation(0, e.getViewYRot(partial) + 90), ahead = Vec3.directionFromRotation(0, e.getViewYRot(partial));
      return e.getEyePosition(partial).add(right.scale(which == 0 ? 1.05 : which == 1 ? -1.05 : 0)).add(0, which == 2 ? 0.8 : 0.2, 0).add(ahead.scale(0.15));
   }

   /** One of the blades is out. */
   public static boolean blade(LivingEntity e) {
      return of(e).edged();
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
   private static HitResult through(ServerPlayer p, Vec3 from, Vec3 look, float damage, int rgb, float mark, Parts.Build b) {
      Vec3 eye = p.getEyePosition(), to = eye.add(look.scale(72 * b.reach()));
      HitResult wall = p.level().clip(new ClipContext(eye, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
      Vec3 end = wall.getLocation();
      for (Entity e : p.level().getEntities(p, new AABB(eye, end).inflate(1), k -> Weapons.isTarget(p, k))) {
         if (e.getBoundingBox().inflate(0.35).clip(eye, end).isPresent() || e.getBoundingBox().inflate(0.35).contains(eye)) {
            e.hurt(p.damageSources().playerAttack(p), damage);
            throwBack(e, look, b.has(Parts.SHOCK) ? 1.3F : 0.6F);
            Vec3 at = e.getBoundingBox().getCenter();
            p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 8, 0.3, 0.4, 0.3, 0.2);
         }
      }
      Steam.boil(p, from, end, 2);
      PowerSystem.broadcast(p, new BeamPayload(from, end, rgb, mark, wall.getType() != HitResult.Type.MISS));
      spread(p, b, wall, damage, rgb);
      return wall;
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
