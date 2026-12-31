package dev.skyforge.ai.gear;

import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.protocol.game.ClientboundSetEntityMotionPacket;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Display;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.CommonHooks;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/** The modules whose work takes more than a moment: the cable, the fire, the cutting beam and the cloak. */
public final class Running {
   private static final ResourceLocation MARK = ResourceLocation.fromNamespaceAndPath("skyforge", "module_disc");
   public static final int ROPE = 0xEFE3C4;
   /** Is this player on their jets? Set differently for the player's own screen and for the server. */
   public static java.util.function.Predicate<net.minecraft.world.entity.player.Player> airborne = p -> false;
   /** The chest seam gathering light, and letting it go. */
   public static final int CHARGE = 0xFFE9D1, SUNBEAM = 0xFFB072;
   private static final int GATHER = 22;
   private static final int CABLE = 0xC8D2DC, CUT = 0xFF3A2A;
   private static final Map<UUID, List<Job>> JOBS = new HashMap<>();

   private static final class Job {
      final String what;
      final int strength;
      int left;
      Vec3 at, speed = Vec3.ZERO;
      LivingEntity foe;
      BlockPos block;
      float done;
      final List<Display.ItemDisplay> pieces = new ArrayList<>();
      final List<LivingEntity> hit = new ArrayList<>();

      Job(String what, int strength, int left) {
         this.what = what;
         this.strength = strength;
         this.left = left;
      }
   }

   private Running() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            tick(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         List<Job> all = JOBS.remove(e.getEntity().getUUID());
         if (all != null) {
            all.forEach(j -> j.pieces.forEach(Display::discard));
         }
      });
   }

   static HitResult look(ServerPlayer p, double range) {
      Vec3 from = p.getEyePosition(), to = from.add(p.getViewVector(1).scale(range));
      BlockHitResult block = p.serverLevel().clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
      Vec3 end = block.getLocation();
      EntityHitResult e = ProjectileUtil.getEntityHitResult(p.serverLevel(), p, from, end, new AABB(from, end).inflate(1), k -> Weapons.isTarget(p, k), 0.3F);
      return e != null ? e : block;
   }

   public static boolean has(LivingEntity e, String effect) {
      return dev.skyforge.ai.forge.Forge.powers(e).stream().anyMatch(p -> p.effects().contains(effect));
   }

   /** Is there a wall right here that this suit can climb? */
   public static boolean grips(net.minecraft.world.entity.player.Player p) {
      if (!p.horizontalCollision && !(p.isShiftKeyDown() && !p.onGround()) || p.isSpectator() || p.getAbilities().flying || p.isPassenger() || !has(p, "climb")) {
         return false;
      }
      if (p instanceof ServerPlayer sp ? PowerSystem.data(sp).flying : airborne.test(p)) {
         return false;
      }
      return p.horizontalCollision || !p.level().noCollision(p, p.getBoundingBox().inflate(0.08, -0.1, 0.08));
   }

   private static void letGo(ServerPlayer p, Job j, double push) {
      p.setDeltaMovement(j.speed.scale(push).add(0, push > 1 ? 0.35 : 0, 0));
      p.connection.send(new ClientboundSetEntityMotionPacket(p));
      add(p, new Job("ease", 0, 100));
   }

   private static void add(ServerPlayer p, Job j) {
      List<Job> all = JOBS.computeIfAbsent(p.getUUID(), k -> new ArrayList<>());
      all.removeIf(k -> k.what.equals(j.what));
      all.add(j);
   }

   /** Called when a module's power is used. True: it was one of ours. */
   public static boolean start(ServerPlayer p, String what, int strength, int seconds, int radius, List<LivingEntity> targets) {
      ServerLevel level = p.serverLevel();
      int ticks = seconds * 20;
      switch (what) {
         case "tether" -> {
            HitResult hit = look(p, 48);
            if (hit.getType() == HitResult.Type.MISS) {
               PowerSystem.message(p, "Nothing in reach of the cable");
               return true;
            }
            Job j = new Job(what, strength, 45);
            j.at = hit.getLocation();
            if (hit instanceof EntityHitResult e && e.getEntity() instanceof LivingEntity foe) {
               j.foe = foe;
            } else if (PowerSystem.data(p).flying) {
               PowerSystem.setFlying(p, false);
            }
            add(p, j);
            PowerSystem.sound(p, SoundEvents.CROSSBOW_SHOOT, 0.9F, 0.8F);
         }
         case "swing" -> {
            Job on = JOBS.getOrDefault(p.getUUID(), List.of()).stream().filter(k -> k.what.equals(what)).findFirst().orElse(null);
            if (on != null) {                      // pressed again: let go, and keep the speed
               JOBS.get(p.getUUID()).remove(on);
               letGo(p, on, 1.2);
               return true;
            }
            Vec3 eye = p.getEyePosition(), hook = null;
            float[] aside = {0, -7, 7, -14, 14};
            for (int i = 0; i < 80 && hook == null; i++) { // the line of sight first, then higher and a little to the sides
               float up = Math.min(p.getXRot(), 0) - i / 5 * 5;
               if (up < -82) {
                  break;
               }
               Vec3 way = Vec3.directionFromRotation(up, p.getYRot() + aside[i % 5]);
               BlockHitResult hit = level.clip(new ClipContext(eye, eye.add(way.scale(48)), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
               if (hit.getType() == HitResult.Type.BLOCK && hit.getLocation().y > eye.y + 3) {
                  hook = hit.getLocation();
               }
            }
            if (hook == null) {
               PowerSystem.message(p, "Nothing up there to hook");
               return true;
            }
            if (PowerSystem.data(p).flying) {
               PowerSystem.setFlying(p, false);
            }
            Job j = new Job(what, strength, 240);
            j.at = hook;
            j.done = (float)Math.max(4, hook.distanceTo(p.position().add(0, 1.2, 0)) * 0.9);
            j.speed = p.getKnownMovement().add(p.getViewVector(1).multiply(1, 0, 1).normalize().scale(0.45));
            add(p, j);
            PowerSystem.sound(p, SoundEvents.CROSSBOW_SHOOT, 0.9F, 1.1F);
         }
         case "hurl" -> {
            // a giant looks over most heads, so it is whoever stands in front that counts, not the crosshair
            Vec3 ahead = p.getViewVector(1).multiply(1, 0, 1).normalize();
            LivingEntity foe = level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(6), k -> Weapons.isTarget(p, k) && p.hasLineOfSight(k)
               && k.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE) < 1 && k.position().subtract(p.position()).multiply(1, 0, 1).normalize().dot(ahead) > 0.7)
               .stream().min(java.util.Comparator.comparingDouble(p::distanceToSqr)).orElse(null);
            if (foe != null) {
               Job j = new Job(what, strength, 26);
               j.foe = foe;
               add(p, j);
               PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.6F);
            } else {
               PowerSystem.message(p, "Nothing close enough to grab");
            }
         }
         case "resize" -> Body.resize(p);
         case "strider" -> Stance.reach(p);
         case "goliath" -> Goliath.toggle(p);
         case "mirage" -> {
            Decoy.send(p, ticks, radius);
            PowerSystem.sound(p, SoundEvents.ILLUSIONER_PREPARE_MIRROR, 1, 1.2F);
         }
         case "grip" -> {
            Job on = JOBS.getOrDefault(p.getUUID(), List.of()).stream().filter(k -> k.what.equals(what)).findFirst().orElse(null);
            if (on != null) {
               on.done = 1;                         // pressed again: let fly
               return true;
            }
            if (!(look(p, 24) instanceof EntityHitResult e && e.getEntity() instanceof LivingEntity foe)) {
               PowerSystem.message(p, "Nothing to grip there");
            } else if (foe.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE) >= 1) {
               PowerSystem.message(p, "Too heavy to lift");
            } else {
               Job j = new Job(what, strength, ticks);
               j.foe = foe;
               add(p, j);
               PowerSystem.sound(p, SoundEvents.BEACON_ACTIVATE, 0.8F, 1.6F);
            }
         }
         case "edge" -> {
            add(p, new Job(what, strength, ticks));
            blades(p, true);
            PowerSystem.sound(p, SoundEvents.AMETHYST_BLOCK_RESONATE, 1, 1.6F);
         }
         case "sunbeam" -> {
            add(p, new Job(what, strength, GATHER + Math.min(ticks, 60)));
            PowerSystem.sound(p, SoundEvents.BEACON_ACTIVATE, 1, 1.7F);
         }
         case "laststand" -> {
            add(p, new Job(what, strength, ticks));
            p.clearFire();
            p.heal(4 + strength);
            p.addEffect(new MobEffectInstance(MobEffects.ABSORPTION, ticks, 3, true, false, true));
            p.addEffect(new MobEffectInstance(MobEffects.DAMAGE_RESISTANCE, ticks, 2, true, false, true));
            p.addEffect(new MobEffectInstance(MobEffects.DAMAGE_BOOST, ticks, 1, true, false, true));
            p.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SPEED, ticks, 1, true, false, true));
            p.addEffect(new MobEffectInstance(MobEffects.FIRE_RESISTANCE, ticks, 0, true, false, true));
            Suit own = SuitHelper.active(p);
            if (own != null) {
               SuitData d = PowerSystem.data(p);
               int cap = SuitHelper.capacity(p, own);
               d.setEnergy(own, d.energy(own, cap) + cap * 0.5F, cap);
               d.heat = 0;
            }
            pulse(p, 7, 4 + strength, 1.1);
            PowerSystem.sound(p, SoundEvents.TOTEM_USE, 0.8F, 1.3F);
         }
         case "torch", "cutter", "veil" -> {
            Job j = new Job(what, strength, ticks);
            j.done = radius;
            add(p, j);
            if (what.equals("veil")) {
               p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, ticks, 0, true, false, true));
               PowerSystem.sound(p, SoundEvents.ILLUSIONER_PREPARE_MIRROR, 0.7F, 1.5F);
            } else {
               PowerSystem.sound(p, what.equals("torch") ? SoundEvents.FIRECHARGE_USE : ModContent.BEAM.get(), 0.9F, what.equals("torch") ? 0.8F : 1.4F);
            }
         }
         case "scatter" -> {
            Job j = new Job(what, strength, 24);
            j.at = look(p, 22).getLocation();
            JOBS.getOrDefault(p.getUUID(), List.of()).stream().filter(k -> k.what.equals(what)).forEach(k -> k.pieces.forEach(Display::discard));
            for (var slot : SuitHelper.ARMOR) {
               Display.ItemDisplay d = EntityType.ITEM_DISPLAY.create(level);
               if (d == null || p.getItemBySlot(slot).isEmpty()) {
                  continue;
               }
               d.setPos(p.getX(), p.getY() + 1.1, p.getZ());
               var tag = d.saveWithoutId(new net.minecraft.nbt.CompoundTag());
               tag.put("item", new net.minecraft.world.item.ItemStack(p.getItemBySlot(slot).getItem()).save(level.registryAccess()));
               tag.putInt("teleport_duration", 2);
               tag.putString("billboard", "center");
               d.load(tag);
               level.addFreshEntity(d);
               j.pieces.add(d);
            }
            add(p, j);
            PowerSystem.sound(p, ModContent.SERVO.get(), 1, 1.5F);
         }
         case "blackout" -> {
            for (LivingEntity t : targets) {
               t.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, ticks, 9), p);
               t.addEffect(new MobEffectInstance(MobEffects.WEAKNESS, ticks, 3), p);
               if (t instanceof Mob m) {
                  m.setTarget(null);
                  m.getNavigation().stop();
               }
               boolean machine = net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE.getKey(t.getType()).getNamespace().equals("skyforge")
                  || t instanceof net.minecraft.world.entity.animal.IronGolem;
               t.invulnerableTime = 0;
               t.hurt(p.damageSources().playerAttack(p), machine ? 6 + strength * 2 : 2);
               level.sendParticles(ParticleTypes.ELECTRIC_SPARK, t.getX(), t.getY() + t.getBbHeight() / 2, t.getZ(), 24, 0.4, 0.6, 0.4, 0.25);
               Suit suit = SuitHelper.active(t);
               if (t instanceof ServerPlayer other && suit != null) {
                  SuitData d = PowerSystem.data(other);
                  int cap = SuitHelper.capacity(other, suit);
                  d.setEnergy(suit, d.energy(suit, cap) - cap * 0.3F, cap);
                  PowerSystem.setFlying(other, false);
                  PowerSystem.message(other, "Systems stalled by a pulse");
               }
            }
            level.sendParticles(ParticleTypes.ELECTRIC_SPARK, p.getX(), p.getY() + 1, p.getZ(), 120, radius * 0.4, 0.8, radius * 0.4, 0.4);
            PowerSystem.sound(p, ModContent.SHUTDOWN.get(), 1, 1.3F);
         }
         case "hush" -> {
            for (LivingEntity t : targets) {
               t.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, ticks, 4), p);
               t.addEffect(new MobEffectInstance(MobEffects.WEAKNESS, ticks, 1), p);
               t.addEffect(new MobEffectInstance(MobEffects.CONFUSION, ticks, 0), p);
               Vec3 away = t.position().subtract(p.position()).multiply(1, 0, 1).normalize();
               t.knockback(0.9, -away.x, -away.z);
               t.hurtMarked = true;
            }
            Vec3 way = p.getViewVector(1);
            for (int i = 1; i <= 3; i++) {
               Vec3 at = p.getEyePosition().add(way.scale(i * 1.6));
               level.sendParticles(ParticleTypes.SONIC_BOOM, at.x, at.y - 0.3, at.z, 1, 0, 0, 0, 0);
            }
            PowerSystem.sound(p, SoundEvents.WARDEN_SONIC_BOOM, 0.7F, 1.5F);
         }
         case "flares" -> {
            for (int i = 0; i < 26; i++) {
               double a = Math.PI * 2 * i / 26, up = 0.25 + (i % 3) * 0.18;
               for (int k = 0; k < 3; k++) {
                  double v = 0.35 + k * 0.12;
                  level.sendParticles(k == 0 ? ParticleTypes.FIREWORK : ParticleTypes.FLAME, p.getX(), p.getY() + 1.3, p.getZ(), 0, Math.cos(a) * v, up, Math.sin(a) * v, 1);
               }
            }
            level.sendParticles(ParticleTypes.FLASH, p.getX(), p.getY() + 1.4, p.getZ(), 1, 0, 0, 0, 0);
            for (LivingEntity t : targets) {
               t.addEffect(new MobEffectInstance(MobEffects.BLINDNESS, ticks, 0), p);
               t.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, ticks, 6), p);
               if (t instanceof Mob m) {
                  m.setTarget(null);
               }
            }
            PowerSystem.sound(p, SoundEvents.FIREWORK_ROCKET_BLAST, 1, 1.2F);
         }
         default -> {
            return false;
         }
      }
      return true;
   }

   private static void tick(ServerPlayer p) {
      if (p.tickCount % 10 == 0) {
         float force = Gear.force(p), guard = Gear.guard(p);
         mark(p, Attributes.ATTACK_DAMAGE, force * 3);
         mark(p, Attributes.ARMOR, guard * 4);
         mark(p, Attributes.ARMOR_TOUGHNESS, guard * 2);
      }
      if (p.tickCount % 60 == 0 && Gear.working(p).stream().anyMatch(m -> m.id().equals("mender_disc"))) {
         Suit suit = SuitHelper.active(p);
         int cap = SuitHelper.capacity(p, suit);
         for (var slot : SuitHelper.ARMOR) {
            var piece = p.getItemBySlot(slot);
            if (piece.isDamaged() && PowerSystem.data(p).spend(suit, cap * 0.002F, cap)) {
               piece.setDamageValue(piece.getDamageValue() - 2);
            }
         }
      }
      List<Job> all = JOBS.get(p.getUUID());
      if (all == null) {
         return;
      }
      boolean dead = !p.isAlive() || p.isSpectator() || !SuitHelper.powered(p);
      for (Job j : List.copyOf(all)) {
         if (dead || j.left-- <= 0 || !step(p, j)) {
            all.remove(j);
            j.pieces.forEach(Display::discard);
            if (j.what.equals("veil")) {
               p.removeEffect(MobEffects.INVISIBILITY);
            }
            if (j.block != null) {
               p.serverLevel().destroyBlockProgress(-p.getId() - 7, j.block, -1);
            }
         }
      }
      if (all.isEmpty()) {
         JOBS.remove(p.getUUID());
      }
   }

   private static void mark(ServerPlayer p, net.minecraft.core.Holder<Attribute> what, float amount) {
      AttributeInstance in = p.getAttribute(what);
      if (in == null) {
         return;
      }
      if (amount == 0) {
         in.removeModifier(MARK);
      } else if (in.getModifier(MARK) == null || in.getModifier(MARK).amount() != amount) {
         in.addOrUpdateTransientModifier(new AttributeModifier(MARK, amount, AttributeModifier.Operation.ADD_VALUE));
      }
   }

   /** Throws back and hurts every enemy close by. */
   static void pulse(ServerPlayer p, double reach, float harm, double push) {
      ServerLevel level = p.serverLevel();
      for (LivingEntity t : level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(reach), k -> Weapons.isTarget(p, k)
         && (k instanceof net.minecraft.world.entity.monster.Enemy || k == p.getLastHurtByMob() || k instanceof Mob m && m.getTarget() == p))) {
         t.invulnerableTime = 0;
         t.hurt(p.damageSources().playerAttack(p), harm);
         Vec3 off = t.position().subtract(p.position()).multiply(1, 0, 1).normalize();
         t.knockback(push, -off.x, -off.z);
         t.hurtMarked = true;
      }
      for (int i = 0; i < 36; i++) {
         double a = Math.PI * 2 * i / 36;
         level.sendParticles(ParticleTypes.FLAME, p.getX(), p.getY() + 0.3, p.getZ(), 0, Math.cos(a), 0.05, Math.sin(a), 0.45);
      }
      PowerSystem.sound(p, ModContent.BOOM.get(), 0.6F, 1.2F);
   }

   /** Tells everyone who can see them to draw the blades for a little longer. */
   private static void blades(ServerPlayer p, boolean on) {
      var o = new com.google.gson.JsonObject();
      o.addProperty("t", "edge");
      o.addProperty("id", p.getId());
      o.addProperty("ticks", on ? 14 : 0);
      dev.skyforge.ai.forge.Forge.show(p, o);
   }

   private static Vec3 seam(ServerPlayer p) {
      return p.position().add(0, p.getBbHeight() * (PowerSystem.data(p).flying ? 0.62 : 0.68), 0).add(p.getViewVector(1).scale(0.35));
   }

   private static Vec3 palm(ServerPlayer p, int side) {
      return p.getEyePosition().add(p.getViewVector(1).scale(0.7)).add(Vec3.directionFromRotation(0, p.getYRot() + 90).scale(0.32 * side)).add(0, -0.35, 0);
   }

   private static boolean step(ServerPlayer p, Job j) {
      ServerLevel level = p.serverLevel();
      Vec3 look = p.getViewVector(1);
      switch (j.what) {
         case "tether" -> {
            if (p.isShiftKeyDown() || j.foe != null && !j.foe.isAlive()) {
               return false;
            }
            Vec3 at = j.foe == null ? j.at : j.foe.getBoundingBox().getCenter();
            PowerSystem.broadcast(p, new BeamPayload(palm(p, 1), at, CABLE, 0.03F, false));
            if (j.foe != null) {
               Vec3 way = p.position().add(look.multiply(1, 0, 1).normalize().scale(1.8)).subtract(j.foe.position());
               if (way.length() < 1.6) {
                  return false;
               }
               double keep = 1 - Mth.clamp(j.foe.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE), 0, 1);
               j.foe.setDeltaMovement(way.normalize().scale(Math.min(1.1, way.length() * 0.4) * keep).add(0, 0.05, 0));
               j.foe.hurtMarked = true;
               return keep > 0;
            }
            Vec3 way = at.subtract(p.getEyePosition());
            p.fallDistance = 0;
            boolean there = way.length() < 1.9;
            p.setDeltaMovement(there ? new Vec3(look.x * 0.25, way.y > -1 ? 0.55 : 0.1, look.z * 0.25) : way.normalize().scale(Math.min(1.5, 0.5 + way.length() * 0.12)));
            p.connection.send(new ClientboundSetEntityMotionPacket(p));
            return !there;
         }
         case "sunbeam" -> {
            Vec3 from = seam(p);
            int age = (int)j.done++;
            if (age < GATHER) {
               PowerSystem.broadcast(p, new BeamPayload(from, from.add(look.scale(0.1)), CHARGE, 0.05F + age * 0.01F, false));
               return true;
            }
            if (age == GATHER) {
               PowerSystem.sound(p, ModContent.BEAM.get(), 1, 0.6F);
               PowerSystem.sound(p, SoundEvents.WARDEN_SONIC_BOOM, 0.4F, 1.8F);
            }
            Vec3 end = level.clip(new ClipContext(p.getEyePosition(), p.getEyePosition().add(look.scale(40)), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p)).getLocation();
            PowerSystem.broadcast(p, new BeamPayload(from, end, SUNBEAM, 0.3F, true));
            level.sendParticles(ParticleTypes.LAVA, end.x, end.y, end.z, 1, 0.1, 0.1, 0.1, 0);
            if ((age - GATHER) % 5 == 0) {
               // it goes through whoever is in the way, up to the first wall
               for (LivingEntity t : level.getEntitiesOfClass(LivingEntity.class, new AABB(from, end).inflate(1.2), k -> Weapons.isTarget(p, k))) {
                  if (t.getBoundingBox().inflate(0.6).clip(from, end).isPresent() || t.getBoundingBox().inflate(0.6).contains(from)) {
                     t.invulnerableTime = 0;
                     t.hurt(p.damageSources().playerAttack(p), 3 + j.strength * 0.5F);
                     t.igniteForSeconds(3);
                  }
               }
            }
         }
         case "grip" -> {
            if (!j.foe.isAlive() || j.foe.level() != level || p.isShiftKeyDown() || j.foe.distanceToSqr(p) > 1600) {
               return false;
            }
            j.foe.fallDistance = 0;
            Vec3 heart = j.foe.getBoundingBox().getCenter();
            if (j.done > 0 || j.left <= 0 || p.swinging && p.swingTime == 1) {
               Vec3 to = look.scale(1.5 + j.strength * 0.1);
               j.foe.setDeltaMovement(to.x, to.y + 0.2, to.z);
               j.foe.hurtMarked = true;
               j.foe.invulnerableTime = 0;
               j.foe.hurt(p.damageSources().playerAttack(p), 3 + j.strength * 0.5F);
               PowerSystem.sound(p, SoundEvents.WARDEN_SONIC_BOOM, 0.4F, 1.7F);
               return false;
            }
            Vec3 to = p.getEyePosition().add(look.scale(4 + j.foe.getBbWidth())).subtract(heart).scale(0.3);
            j.foe.setDeltaMovement(to.length() > 1.6 ? to.normalize().scale(1.6) : to);
            j.foe.hurtMarked = true;
            PowerSystem.broadcast(p, new BeamPayload(palm(p, 1), heart, 0x9FD8FF, 0.02F, false));
            level.sendParticles(ParticleTypes.ELECTRIC_SPARK, heart.x, heart.y, heart.z, 2, j.foe.getBbWidth() * 0.5, j.foe.getBbHeight() * 0.4, j.foe.getBbWidth() * 0.5, 0.02);
         }
         case "edge" -> {
            float size = p.getScale();
            if (j.left % 10 == 0) {
               blades(p, j.left > 0);
            }
            boolean cut = p.swinging && p.swingTime == 1;
            if (cut) {
               for (LivingEntity t : level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(3.4 * size), k -> Weapons.isTarget(p, k) && p.hasLineOfSight(k))) {
                  if (t.getBoundingBox().getCenter().subtract(p.getEyePosition()).normalize().dot(look) > 0.55) {
                     t.invulnerableTime = 0;
                     t.hurt(p.damageSources().playerAttack(p), 5 + j.strength * 0.5F);
                     level.sendParticles(ParticleTypes.SWEEP_ATTACK, t.getX(), t.getY() + t.getBbHeight() / 2, t.getZ(), 1, 0, 0, 0, 0);
                  }
               }
               PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_SWEEP, 0.8F, 1.5F);
            }
         }
         case "laststand" -> {
            if (j.left % 40 == 0 && j.left > 0) {
               pulse(p, 4.5, 2 + j.strength * 0.4F, 0.6);
            }
            if (j.left % 3 == 0) {
               level.sendParticles(ParticleTypes.SMALL_FLAME, p.getX(), p.getY() + 0.9, p.getZ(), 3, 0.35, 0.6, 0.35, 0.01);
            }
         }
         case "ease" -> {
            p.fallDistance = 0;
            return !p.onGround() || j.left > 96;
         }
         case "swing" -> {
            p.fallDistance = 0;
            if (p.isShiftKeyDown()) {
               letGo(p, j, 0.8);
               return false;
            }
            Vec3 chest = p.position().add(0, 1.2, 0), flat = look.multiply(1, 0, 1).normalize();
            // a weight on a line: it falls, the wearer leans the way they look, and the line pulls it round
            j.speed = j.speed.add(0, -0.075, 0).add(flat.scale(0.03)).scale(0.996);
            Vec3 next = chest.add(j.speed), out = next.subtract(j.at);
            j.done = Math.max(4, j.done - 0.05F);
            if (out.length() > j.done) {
               Vec3 held = j.at.add(out.normalize().scale(j.done));
               j.speed = held.subtract(chest);
            }
            if (j.speed.length() > 1.7) {
               j.speed = j.speed.normalize().scale(1.7);
            }
            int age = 240 - j.left;
            boolean struck = age > 4 && (p.horizontalCollision || p.onGround() && age > 12);
            boolean over = age > 8 && j.speed.y > 0 && chest.subtract(j.at).multiply(1, 0, 1).dot(j.speed) > 0 && j.at.y - chest.y < j.done * 0.55;
            if (struck || over) {
               letGo(p, j, struck ? 0.3 : 1.2);
               return false;
            }
            PowerSystem.broadcast(p, new BeamPayload(chest.add(0, 0.9, 0), j.at, ROPE, 0.03F, false));
            p.setDeltaMovement(j.speed);
            p.connection.send(new ClientboundSetEntityMotionPacket(p));
         }
         case "hurl" -> {
            if (!j.foe.isAlive() || j.foe.level() != level || j.foe.distanceToSqr(p) > 400) {
               return false;
            }
            j.foe.fallDistance = 0;
            if (j.left > 0) {
               Vec3 to = p.position().add(look.multiply(1, 0, 1).normalize().scale(1.2)).add(0, p.getBbHeight() * 0.9, 0).subtract(j.foe.position());
               j.foe.setDeltaMovement(to.scale(0.45));
            } else {
               j.foe.invulnerableTime = 0;
               j.foe.hurt(p.damageSources().playerAttack(p), 2 + j.strength * 0.6F);
               j.foe.setDeltaMovement(look.scale(1 + j.strength * 0.12).add(0, 0.35, 0));
               PowerSystem.sound(p, ModContent.BOOM.get(), 0.6F, 1.5F);
            }
            j.foe.hurtMarked = true;
         }
         case "torch" -> {
            for (int side = -1; side <= 1; side += 2) {
               Vec3 from = palm(p, side);
               for (int i = 0; i < 5; i++) {
                  Vec3 way = look.add((level.random.nextDouble() - 0.5) * 0.28, (level.random.nextDouble() - 0.5) * 0.28, (level.random.nextDouble() - 0.5) * 0.28);
                  level.sendParticles(i == 4 ? ParticleTypes.SMOKE : ParticleTypes.FLAME, from.x, from.y, from.z, 0, way.x, way.y, way.z, 0.5 + level.random.nextDouble() * 0.25);
               }
            }
            if (j.left % 8 == 0) {
               for (LivingEntity t : level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(j.done), k -> Weapons.isTarget(p, k) && p.hasLineOfSight(k))) {
                  Vec3 to = t.getBoundingBox().getCenter().subtract(p.getEyePosition());
                  if (to.length() <= j.done && to.normalize().dot(look) > 0.82) {
                     t.igniteForSeconds(5);
                     t.invulnerableTime = 0;
                     t.hurt(p.damageSources().playerAttack(p), 1 + j.strength * 0.4F);
                  }
               }
               level.playSound(null, p.blockPosition(), SoundEvents.BLAZE_SHOOT, SoundSource.PLAYERS, 0.4F, 0.7F);
            }
         }
         case "scatter" -> {
            // out for twelve ticks on four different curves, then home again
            float t = (24 - j.left) / 12F, way = t <= 1 ? t : 2 - t;
            Vec3 home = p.position().add(0, 1.1, 0), right = Vec3.directionFromRotation(0, p.getYRot() + 90);
            for (int i = 0; i < j.pieces.size(); i++) {
               double bend = Math.sin(Math.min(1, way) * Math.PI) * 1.8;
               Vec3 at = home.lerp(j.at, way).add(right.scale((i % 2 == 0 ? 1 : -1) * bend)).add(0, (i < 2 ? 0.7 : -0.3) * bend, 0);
               j.pieces.get(i).setPos(at);
               level.sendParticles(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 1, 0.05, 0.05, 0.05, 0);
               for (LivingEntity foe : level.getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 1.8, 1.8, 1.8), k -> Weapons.isTarget(p, k) && !j.hit.contains(k))) {
                  j.hit.add(foe);
                  foe.invulnerableTime = 0;
                  foe.hurt(p.damageSources().playerAttack(p), 4 + j.strength);
                  Vec3 off = foe.position().subtract(p.position()).normalize();
                  foe.knockback(0.8, -off.x, -off.z);
                  level.playSound(null, foe.blockPosition(), SoundEvents.ANVIL_LAND, SoundSource.PLAYERS, 0.4F, 1.6F);
               }
            }
         }
         case "cutter" -> {
            HitResult hit = look(p, 14);
            Vec3 end = hit.getLocation();
            PowerSystem.broadcast(p, new BeamPayload(palm(p, 1), end, CUT, 0.05F, false));
            BlockPos was = j.block;
            j.block = hit instanceof BlockHitResult b && b.getType() == HitResult.Type.BLOCK ? b.getBlockPos() : null;
            if (was != null && !was.equals(j.block)) {
               level.destroyBlockProgress(-p.getId() - 7, was, -1);
               j.done = 0;
            }
            if (hit instanceof EntityHitResult e && j.left % 10 == 0) {
               e.getEntity().hurt(p.damageSources().playerAttack(p), 3);
            }
            if (j.block != null) {
               BlockState s = level.getBlockState(j.block);
               float hard = s.getDestroySpeed(level, j.block);
               if (hard < 0 || hard > 60 || !p.mayInteract(level, j.block) || !p.mayBuild()) {
                  return true;
               }
               if (was == null) {
                  j.done = 0;
               }
               j.done += 0.55F / Math.max(0.4F, hard);
               level.sendParticles(ParticleTypes.LAVA, end.x, end.y, end.z, 1, 0.05, 0.05, 0.05, 0);
               level.destroyBlockProgress(-p.getId() - 7, j.block, (int)Math.min(9, j.done * 10));
               if (j.done >= 1) {
                  level.destroyBlockProgress(-p.getId() - 7, j.block, -1);
                  breakBlock(p, j.block);
                  j.block = null;
                  j.done = 0;
               }
            }
         }
         case "veil" -> {
            if (j.left % 10 == 0) {
               level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(j.done), m -> m.getTarget() == p).forEach(m -> m.setTarget(null));
            }
         }
         default -> {
         }
      }
      return true;
   }

   /** Breaks and drops a block whatever is in the hand, unless a claim or the game rules say no. */
   public static boolean breakBlock(ServerPlayer p, BlockPos at) {
      ServerLevel level = p.serverLevel();
      BlockState s = level.getBlockState(at);
      return !CommonHooks.fireBlockBreak(level, p.gameMode.getGameModeForPlayer(), p, at, s).isCanceled() && level.destroyBlock(at, !p.getAbilities().instabuild, p);
   }
}
