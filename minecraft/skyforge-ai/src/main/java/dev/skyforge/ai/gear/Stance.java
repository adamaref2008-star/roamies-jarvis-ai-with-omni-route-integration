package dev.skyforge.ai.gear;

import com.google.gson.JsonObject;
import com.mojang.serialization.Codec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.Supplier;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingEvent;
import net.neoforged.neoforge.event.entity.living.LivingFallEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * The shape a suit has folded itself into, and the arms on its back. Both are written on the chest piece, so everyone who can see the
 * wearer knows them without being told. motion/Kit.java and motion/Strider.java draw them.
 */
public final class Stance {
   public enum Shape {
      STANDARD("Standard", 0, 0, 0, 0), ASSAULT("Assault", 1, 0, -0.5F, 0), SWIFT("Swift", 0, 2, -0.5F, 0.25F), GUARDIAN("Guardian", 0, -1, 2, -0.2F), SIEGE("Siege", 2, 0, 1, -1),
      STEALTH("Stealth", 0, 0, -0.5F, 0), OVERDRIVE("Overdrive", 2.5F, 2, -1, 0.2F);

      public final String label;
      final float force, guard;
      public final float walk;
      final int swift;

      Shape(String label, float force, int swift, float guard, float walk) {
         this.label = label;
         this.force = force;
         this.swift = swift;
         this.guard = guard;
         this.walk = walk;
      }
   }

   private static final int ADAPT = 16, ARMS = 32, FRAME = 64, HOLD = 40;
   private static final ResourceLocation MARK = ResourceLocation.fromNamespaceAndPath("skyforge", "suit_shape");
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "skyforge");
   private static final Supplier<DataComponentType<Integer>> STATE = PARTS.register("suit_shape",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());

   private static final class Now {
      int changed = -HOLD, hurt = -1000, blast = -1000, fought = -1000, strike, swat, shell, side;
   }

   private static final Map<UUID, Now> ALL = new HashMap<>();

   private Stance() {
   }

   static void register(IEventBus bus) {
      PARTS.register(bus);
      FlightStyle.register(bus);
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            tick(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> ALL.remove(e.getEntity().getUUID()));
      NeoForge.EVENT_BUS.addListener((LivingDamageEvent.Post e) -> {
         int time = e.getEntity().level().isClientSide ? 0 : e.getEntity().getServer().getTickCount();
         if (e.getEntity() instanceof ServerPlayer p) {
            of(p).hurt = time;
            if (e.getSource().is(DamageTypeTags.IS_EXPLOSION)) {
               of(p).blast = time;
            }
         }
         if (e.getSource().getEntity() instanceof ServerPlayer p) {
            of(p).fought = time;
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingIncomingDamageEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && arms(p) && !framed(p) && FlightStyle.limb(p) == FlightStyle.Limb.GUARD && e.getSource().getSourcePosition() != null) {
            e.setAmount(e.getAmount() * (1 - 0.04F * FlightStyle.arms(p)));       // the more arms, the less gets past them
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingEvent.LivingVisibilityEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && shape(p) == Shape.STEALTH && p.server.getTickCount() - of(p).fought > 60) {
            e.modifyVisibility(0.3);
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingFallEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && arms(p)) {
            e.setDamageMultiplier(e.getDamageMultiplier() * 0.3F);      // the lower pair takes the weight
         }
      });
   }

   private static Now of(ServerPlayer p) {
      return ALL.computeIfAbsent(p.getUUID(), k -> new Now());
   }

   private static int state(LivingEntity e) {
      return SuitHelper.powered(e) ? SuitHelper.socket(e).getOrDefault(STATE.get(), 0) : 0;
   }

   public static Shape shape(LivingEntity e) {
      return Shape.values()[Math.min(state(e) & 15, Shape.values().length - 1)];
   }

   public static boolean adapts(LivingEntity e) {
      return (state(e) & ADAPT) != 0;
   }

   public static boolean arms(LivingEntity e) {
      return (state(e) & ARMS) != 0;
   }

   /** The Goliath Frame is out. It takes the place of the shapes' plates and of the arms. */
   static boolean framed(LivingEntity e) {
      return (state(e) & FRAME) != 0;
   }

   static void frame(ServerPlayer p, boolean on) {
      int s = state(p);
      write(p, on ? s & ADAPT | FRAME : s & ~FRAME);
   }

   private static void write(ServerPlayer p, int state) {
      ItemStack chest = SuitHelper.socket(p);
      if (state == 0) {
         chest.remove(STATE.get());
      } else {
         chest.set(STATE.get(), state);
      }
   }

   /** The key: the next shape, then the one that chooses for itself, then round again. */
   public static String next(ServerPlayer p) {
      if (SuitHelper.active(p) == null || !SuitHelper.powered(p)) {
         return "Put a powered suit on first";
      }
      if (framed(p)) {
         return "Fold the Goliath Frame away first";
      }
      int s = state(p), at = adapts(p) ? Shape.values().length : s & 15;
      at = (at + 1) % (Shape.values().length + 1);
      if (at == Shape.SIEGE.ordinal() && (PowerSystem.data(p).flying || !p.onGround())) {
         at++;                                       // needs ground to brace on
      }
      return turn(p, at);
   }

   /** The same from the menu: a shape by its number, one past the last to let the suit choose. */
   static String pick(ServerPlayer p, int at) {
      if (at < 0 || at > Shape.values().length || SuitHelper.active(p) == null || !SuitHelper.powered(p)) {
         return "Put a powered suit on first";
      }
      if (framed(p)) {
         return "Fold the Goliath Frame away first";
      }
      if (at == Shape.SIEGE.ordinal() && (PowerSystem.data(p).flying || !p.onGround())) {
         return "Siege needs ground to brace on";
      }
      return turn(p, at);
   }

   /** The menu's button for the arms. */
   static String toggle(ServerPlayer p) {
      if (!Running.has(p, "strider")) {
         return "Fit a Strider Arms module first";
      }
      reach(p);
      return "";
   }

   private static String turn(ServerPlayer p, int at) {
      int s = state(p);
      if (at == Shape.values().length) {
         write(p, s & ARMS | ADAPT);
         return "Adaptive: the suit picks its own shape";
      }
      write(p, s & ARMS | at);
      fold(p);
      return switch (Shape.values()[at]) {
         case STANDARD -> "Standard shape";
         case ASSAULT -> "Assault: hits harder, thinner armour";
         case SWIFT -> "Swift: flies and runs faster, thinner armour";
         case GUARDIAN -> "Guardian: much more armour, slower";
         case SIEGE -> "Siege: braced in place. Hold fire for the shoulder cannons";
         case STEALTH -> "Stealth: lights out, mobs notice you late. Sneak to vanish";
         case OVERDRIVE -> "Overdrive: hits and flies at full power until the core runs low";
      };
   }

   private static void fold(ServerPlayer p) {
      of(p).changed = p.server.getTickCount();
      PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 0.8F);
      PowerSystem.sound(p, SoundEvents.ARMOR_EQUIP_NETHERITE.value(), 0.7F, 0.9F);
   }

   /** The module's key: arms out, or folded away. */
   static void reach(ServerPlayer p) {
      if (framed(p)) {
         PowerSystem.message(p, "Fold the Goliath Frame away first");
         return;
      }
      write(p, state(p) ^ ARMS);
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, arms(p) ? 0.65F : 1.2F);
      PowerSystem.sound(p, SoundEvents.PISTON_EXTEND, 0.5F, 1.6F);
   }

   private static void tick(ServerPlayer p) {
      Goliath.tick(p);
      int s = state(p);
      Shape shape = shape(p);
      if (p.tickCount % 10 == 0) {
         mark(p, Attributes.MOVEMENT_SPEED, framed(p) ? -0.25F : shape.walk, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL);
         mark(p, Attributes.JUMP_STRENGTH, shape == Shape.SIEGE ? -1 : 0, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL);
         boolean builds = (s & ARMS) != 0 && !framed(p) && FlightStyle.limb(p) == FlightStyle.Limb.BUILD;
         mark(p, Attributes.BLOCK_INTERACTION_RANGE, builds ? 1 + 0.5F * FlightStyle.arms(p) : 0, AttributeModifier.Operation.ADD_VALUE);
         mark(p, Attributes.BLOCK_BREAK_SPEED, builds ? 0.1F * FlightStyle.arms(p) : 0, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL);
         mark(p, Attributes.KNOCKBACK_RESISTANCE, shape == Shape.SIEGE || framed(p) ? 1 : shape == Shape.GUARDIAN ? 0.6F : 0, AttributeModifier.Operation.ADD_VALUE);
      }
      if (s == 0 || framed(p)) {
         return;
      }
      Now n = of(p);
      SuitData d = PowerSystem.data(p);
      int time = p.server.getTickCount();
      if (shape == Shape.SIEGE && d.flying) {
         write(p, s & ~15);
         fold(p);
         return;
      }
      if (!special(p, s, shape, n, d, time)) {
         return;
      }
      if ((s & ADAPT) != 0 && time % 5 == 0 && time - n.changed > HOLD) {
         Shape want = d.flying && d.boosting ? Shape.SWIFT : time - n.blast < 160 || time - n.hurt < 80 && p.getHealth() < p.getMaxHealth() * 0.6F ? Shape.GUARDIAN
            : time - n.fought < 100 || d.firing ? Shape.ASSAULT : time - n.hurt < 80 ? Shape.GUARDIAN : p.isSprinting() ? Shape.SWIFT : p.isCrouching() && !d.flying ? Shape.STEALTH : Shape.STANDARD;
         if (want != shape) {
            write(p, s & ~15 | want.ordinal());
            fold(p);
            return;
         }
      }
      if (shape == Shape.SIEGE && d.firing && time >= n.shell) {
         n.shell = time + 11;
         cannon(p, n.side++ % 2 == 0 ? 1 : -1);
      }
      if ((s & ARMS) != 0) {
         limbs(p, s, n, d, time);
      }
   }

   /** Stealth and overdrive live off the core. False when it can't feed them and the suit has gone back to standard. */
   private static boolean special(ServerPlayer p, int s, Shape shape, Now n, SuitData d, int time) {
      if (shape != Shape.STEALTH && shape != Shape.OVERDRIVE) {
         return true;
      }
      Suit suit = SuitHelper.active(p);
      int cap = SuitHelper.capacity(p, suit);
      boolean hidden = shape == Shape.STEALTH && p.isCrouching() && !d.flying && !d.firing && time - n.fought > 60;
      if (time % 20 == 0 && !p.getAbilities().instabuild) {
         boolean fed = d.spend(suit, shape == Shape.OVERDRIVE ? 14 : hidden ? 8 : 2, cap);
         if (!fed || shape == Shape.OVERDRIVE && d.energy(suit, cap) < cap * 0.08F) {
            write(p, s & ~15);
            fold(p);
            PowerSystem.message(p, shape == Shape.OVERDRIVE ? "Core nearly empty: overdrive off" : "No energy left to hide with");
            return false;
         }
      }
      if (hidden && time % 4 == 0) {
         p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 8, 0, true, false));
      }
      return true;
   }

   static void mark(ServerPlayer p, net.minecraft.core.Holder<net.minecraft.world.entity.ai.attributes.Attribute> what, float amount, AttributeModifier.Operation how) {
      var a = p.getAttribute(what);
      if (a == null) {
         return;
      }
      AttributeModifier was = a.getModifier(MARK);
      if (amount == 0) {
         if (was != null) {
            a.removeModifier(MARK);
         }
      } else if (was == null || was.amount() != amount) {
         a.addOrUpdateTransientModifier(new AttributeModifier(MARK, amount, how));
      }
   }

   private static void cannon(ServerPlayer p, int side) {
      ServerLevel level = p.serverLevel();
      Vec3 from = p.getEyePosition().add(Vec3.directionFromRotation(0, p.getYRot() + 90).scale(0.55 * side)).add(p.getViewVector(1).scale(0.9)).add(0, 0.12, 0);
      HitResult hit = Running.look(p, 56);
      PowerSystem.broadcast(p, new BeamPayload(from, hit.getLocation(), 0xFFC070, 0.09F, hit.getType() != HitResult.Type.MISS));
      PowerSystem.sound(p, SoundEvents.GENERIC_EXPLODE.value(), 0.45F, 1.7F);
      level.sendParticles(ParticleTypes.EXPLOSION, hit.getLocation().x, hit.getLocation().y, hit.getLocation().z, 1, 0, 0, 0, 0);
      Vec3 at = hit.getLocation();
      for (LivingEntity t : level.getEntitiesOfClass(LivingEntity.class, new net.minecraft.world.phys.AABB(at, at).inflate(1.8), k -> Weapons.isTarget(p, k))) {
         t.invulnerableTime = 0;
         t.hurt(p.damageSources().playerAttack(p), hit instanceof EntityHitResult e && e.getEntity() == t ? 9 : 4);
      }
   }

   /** The arms hit what comes close, knock arrows away, and cost the core a little all the time. */
   private static void limbs(ServerPlayer p, int s, Now n, SuitData d, int time) {
      Suit suit = SuitHelper.active(p);
      int cap = SuitHelper.capacity(p, suit), count = FlightStyle.arms(p);
      FlightStyle.Limb job = FlightStyle.limb(p);
      if (time % 20 == 0 && (!Running.has(p, "strider") || !p.getAbilities().instabuild && !d.spend(suit, count * 0.75F, cap))) {
         write(p, s & ~ARMS);
         PowerSystem.sound(p, ModContent.SERVO.get(), 1, 1.2F);
         return;
      }
      ServerLevel level = p.serverLevel();
      if (time >= n.swat && (job == FlightStyle.Limb.AUTO || job == FlightStyle.Limb.GUARD)) {
         for (Projectile q : level.getEntitiesOfClass(Projectile.class, p.getBoundingBox().inflate(job == FlightStyle.Limb.GUARD ? 4 : 3), q -> q.getOwner() != p && !q.onGround() && q.getDeltaMovement().lengthSqr() > 0.05)) {
            Vec3 to = p.getBoundingBox().getCenter().subtract(q.position());
            if (to.dot(q.getDeltaMovement()) > 0) {
               q.setDeltaMovement(q.getDeltaMovement().scale(-0.35).add(0, 0.12, 0));
               q.hurtMarked = true;
               n.swat = time + (job == FlightStyle.Limb.GUARD ? 32 : 96) / count;
               swing(p, n, q.getId(), n.side++ % 2);
               PowerSystem.sound(p, SoundEvents.SHIELD_BLOCK, 0.7F, 1.5F);
               break;
            }
         }
      }
      if (time < n.strike || job == FlightStyle.Limb.BUILD) {
         return;
      }
      n.strike = time + 4;
      LivingEntity foe = level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(job == FlightStyle.Limb.FIGHT ? 3.4 : 2.6, 1.6, job == FlightStyle.Limb.FIGHT ? 3.4 : 2.6),
         k -> Weapons.isTarget(p, k) && (k instanceof Enemy || k instanceof Mob m && m.getTarget() == p) && p.hasLineOfSight(k)).stream().min(Comparator.comparingDouble(k -> k.distanceToSqr(p))).orElse(null);
      if (foe == null || !p.getAbilities().instabuild && !d.spend(suit, 8, cap)) {
         return;
      }
      n.strike = time + Math.max(5, Math.round(52F / count * (job == FlightStyle.Limb.FIGHT ? 0.7F : job == FlightStyle.Limb.GUARD ? 1.7F : 1)));
      swing(p, n, foe.getId(), n.side++ % count);
      foe.invulnerableTime = 0;
      foe.hurt(p.damageSources().playerAttack(p), 5 + Gear.force(p));
      foe.knockback(0.35, p.getX() - foe.getX(), p.getZ() - foe.getZ());
      Vec3 at = foe.getBoundingBox().getCenter();
      level.sendParticles(ParticleTypes.CRIT, at.x, at.y, at.z, 6, 0.2, 0.2, 0.2, 0.2);
      PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_STRONG, 0.6F, 1.35F);
   }

   private static void swing(ServerPlayer p, Now n, int at, int arm) {
      JsonObject o = new JsonObject();
      o.addProperty("t", "limb");
      o.addProperty("who", p.getId());
      o.addProperty("at", at);
      o.addProperty("arm", arm);
      Forge.show(p, o);
   }
}
