package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.MissileEntity;
import dev.skyforge.weapon.Weapons;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.protocol.game.ClientboundSetEntityMotionPacket;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LightningBolt;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.item.BoneMealItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
import net.neoforged.neoforge.event.entity.living.LivingEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.network.PacketDistributor;
import org.joml.Vector3f;

/** Runs the designed mechanics. All of it happens on the server. */
public final class Powers {
   private static final ResourceLocation FRAME = ResourceLocation.fromNamespaceAndPath("skyforge", "forged_frame");
   private static final Map<UUID, Map<String, Integer>> READY = new HashMap<>();
   private static final Map<UUID, Boolean> AIRBORNE = new HashMap<>();
   private static boolean busy;                    // a power's own damage must not set off more powers

   private Powers() {
   }

   static void listen() {
      var bus = NeoForge.EVENT_BUS;
      bus.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && p.isAlive()) {
            tick(p);
         }
      });
      bus.addListener((LivingDamageEvent.Post e) -> {
         if (busy || e.getNewDamage() <= 0) {
            return;
         }
         Entity by = e.getSource().getEntity();
         if (e.getEntity() instanceof ServerPlayer p && p.isAlive()) {
            LivingEntity foe = by instanceof LivingEntity l && l != p ? l : null;
            fire(p, "hurt", foe);
            if (p.getHealth() < p.getMaxHealth() * 0.35F) {
               fire(p, "low_health", foe);
            }
         }
         if (by instanceof ServerPlayer p && e.getEntity() != p) {
            fire(p, "hit", e.getEntity());
         }
      });
      bus.addListener((LivingDeathEvent e) -> {
         if (!busy && e.getSource().getEntity() instanceof ServerPlayer p && e.getEntity() != p) {
            fire(p, "kill", e.getEntity());
         }
      });
      bus.addListener((LivingEvent.LivingJumpEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            fire(p, "jump", null);
         }
      });
      bus.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         READY.remove(e.getEntity().getUUID());
         AIRBORNE.remove(e.getEntity().getUUID());
      });
   }

   private static void tick(ServerPlayer p) {
      Suit suit = SuitHelper.powered(p) ? SuitHelper.active(p) : null;
      Blueprint b = suit != null && SuitHelper.fullSet(p, suit) ? Forge.of(suit) : null;
      SuitData d = PowerSystem.data(p);
      frame(p, Attributes.ATTACK_DAMAGE, b == null ? 0 : b.punch * 1.4, AttributeModifier.Operation.ADD_VALUE);
      frame(p, Attributes.MOVEMENT_SPEED, b == null || d.flying ? 0 : b.run * 0.16, AttributeModifier.Operation.ADD_MULTIPLIED_BASE);
      frame(p, Attributes.STEP_HEIGHT, b == null || b.run < 3 ? 0 : 0.6, AttributeModifier.Operation.ADD_VALUE);
      frame(p, Attributes.JUMP_STRENGTH, b == null ? 0 : b.jump * 0.1, AttributeModifier.Operation.ADD_MULTIPLIED_BASE);
      frame(p, Attributes.SCALE, b == null ? 0 : b.size - 1, AttributeModifier.Operation.ADD_MULTIPLIED_BASE);
      boolean ground = p.onGround();
      boolean landed = ground && Boolean.TRUE.equals(AIRBORNE.get(p.getUUID()));
      AIRBORNE.put(p.getUUID(), !ground && (d.flying || p.getDeltaMovement().y < -0.6 || (landed || Boolean.TRUE.equals(AIRBORNE.get(p.getUUID())))));
      if (suit == null) {
         return;
      }
      CoreSpec c = Forge.coreIn(p);
      if (c != null && !p.getAbilities().instabuild) {
         int cap = SuitHelper.capacity(p, suit);
         float extra = suit.regen * (c.recharge - 1) * (d.flying ? 0.15F : ground ? 2 : 0.5F);
         d.setEnergy(suit, d.energy(suit, cap) + extra, cap);
         d.heat = Math.max(0, d.heat - c.cooling * 0.2F);
      }
      if (landed) {
         fire(p, "landing", null);
      }
      if (p.tickCount % 20 == 0) {
         for (Power power : Forge.powers(p)) {
            boolean now = switch (power.trigger()) {
               case "always" -> true;
               case "flying" -> d.flying;
               case "boosting" -> d.flying && d.boosting;
               case "sneaking" -> p.isShiftKeyDown();
               case "in_water" -> p.isInWater();
               case "at_night" -> p.level().isNight();
               case "on_fire" -> p.isOnFire() || p.isInLava();
               default -> false;
            };
            if (now) {
               use(p, power, null, true);
            }
         }
      }
   }

   private static void frame(LivingEntity e, Holder<Attribute> attr, double amount, AttributeModifier.Operation op) {
      AttributeInstance in = e.getAttribute(attr);
      if (in == null) {
         return;
      }
      AttributeModifier old = in.getModifier(FRAME);
      if (amount == 0) {
         if (old != null) {
            in.removeModifier(FRAME);
         }
      } else if (old == null || old.amount() != amount) {
         in.addOrUpdateTransientModifier(new AttributeModifier(FRAME, amount, op));
      }
   }

   private static void fire(ServerPlayer p, String trigger, LivingEntity foe) {
      for (Power power : Forge.powers(p)) {
         if (power.trigger().equals(trigger)) {
            use(p, power, foe, false);
         }
      }
   }

   /** The key, or a spoken order: a power by its name, or by its number. */
   static String press(ServerPlayer p, String name) {
      List<Power> all = Forge.keyed(p);
      if (all.isEmpty()) {
         return "The suit they are wearing has no power that works on a key.";
      }
      Power pick = null;
      for (int i = 0; i < all.size(); i++) {
         String n = all.get(i).name().toLowerCase(Locale.ROOT), want = name.toLowerCase(Locale.ROOT);
         if (want.equals(String.valueOf(i + 1)) || n.equals(want) || (pick == null && !want.isEmpty() && (n.contains(want) || want.contains(n)))) {
            pick = all.get(i);
         }
      }
      if (pick == null && name.isEmpty()) {
         pick = all.get(0);
      }
      return pick == null ? "Powers on this suit: " + String.join(", ", all.stream().map(Power::name).toList()) + "." : use(p, pick, null, false);
   }

   private static String use(ServerPlayer p, Power power, LivingEntity foe, boolean held) {
      Suit suit = SuitHelper.active(p);
      SuitData d = PowerSystem.data(p);
      Map<String, Integer> ready = READY.computeIfAbsent(p.getUUID(), k -> new HashMap<>());
      int now = p.server.getTickCount(), wait = ready.getOrDefault(power.name(), 0) - now;
      if (!held && wait > 0) {
         return power.name() + " is ready again in " + Mth.ceil(wait / 20F) + " seconds.";
      }
      if (!d.spend(suit, power.energy(), SuitHelper.capacity(p, suit))) {
         if (power.trigger().equals("key")) {
            PowerSystem.message(p, "Not enough power for " + power.name());
         }
         return "Not enough suit power for " + power.name() + ".";
      }
      if (!held) {
         int ticks = Math.round(power.cooldown() * 20);
         ready.put(power.name(), now + ticks);
         JsonObject o = new JsonObject();
         o.addProperty("t", "used");
         o.addProperty("name", power.name());
         o.addProperty("ticks", ticks);
         PacketDistributor.sendToPlayer(p, Note.of(o));
      }
      boolean before = busy;
      busy = true;
      try {
         new Use(p, power, foe, held, colour(p, suit)).run();
      } finally {
         busy = before;
      }
      return power.name() + " used.";
   }

   static int colour(ServerPlayer p, Suit suit) {
      Blueprint b = Forge.of(suit);
      CoreSpec c = Forge.coreIn(p);
      return b != null ? b.glow : c != null ? c.colour : 0x7FE8FF;
   }

   /** One use of one power. */
   private static final class Use {
      final ServerPlayer p;
      final ServerLevel level;
      final Power power;
      final LivingEntity foe;
      final boolean held;
      final int colour, n, ticks;
      final DustParticleOptions dust;
      Vec3 centre;
      List<LivingEntity> targets = List.of();

      Use(ServerPlayer p, Power power, LivingEntity foe, boolean held, int colour) {
         this.p = p;
         this.level = p.serverLevel();
         this.power = power;
         this.foe = foe;
         this.held = held;
         this.colour = colour;
         this.n = power.strength();
         this.ticks = held ? 50 : power.seconds() * 20;
         this.dust = new DustParticleOptions(new Vector3f((colour >> 16 & 255) / 255F, (colour >> 8 & 255) / 255F, (colour & 255) / 255F), 1.3F);
      }

      void run() {
         aim();
         for (String e : power.effects()) {
            effect(e);
         }
         if (!held && power.effects().stream().anyMatch(Power.HARM::contains)) {
            ring(centre, Math.min(power.radius(), 10));
         }
      }

      private void aim() {
         centre = p.position().add(0, 1, 0);
         if (power.where().equals("aim")) {
            if (foe != null) {
               centre = foe.getBoundingBox().getCenter();
            } else {
               HitResult hit = look(48);
               centre = hit instanceof EntityHitResult e ? e.getEntity().getBoundingBox().getCenter() : hit.getLocation();
               PowerSystem.broadcast(p, new BeamPayload(p.getEyePosition().add(p.getViewVector(1).scale(0.6)).add(0, -0.35, 0), centre, colour, 0.12F, true));
            }
         }
         double r = power.radius();
         boolean picked = power.where().equals("aim") && !held;
         targets = level.getEntitiesOfClass(LivingEntity.class, AABB.ofSize(centre, r * 2, r * 2, r * 2),
            e -> Weapons.isTarget(p, e) && e.getBoundingBox().getCenter().distanceTo(centre) <= r + 1
               && (e == foe || picked || e instanceof Enemy || e == p.getLastHurtMob() || e == p.getLastHurtByMob() || e instanceof Mob m && m.getTarget() == p));
         if (targets.size() > 24) {
            targets = targets.stream().sorted(Comparator.comparingDouble(e -> e.position().distanceToSqr(centre))).limit(24).toList();
         }
      }

      private HitResult look(double range) {
         Vec3 from = p.getEyePosition(), to = from.add(p.getViewVector(1).scale(range));
         BlockHitResult block = level.clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
         Vec3 end = block.getLocation();
         EntityHitResult e = ProjectileUtil.getEntityHitResult(level, p, from, end, new AABB(from, end).inflate(1), k -> Weapons.isTarget(p, k), 0.4F);
         return e != null ? e : block;
      }

      private void each(Consumer<LivingEntity> work) {
         targets.forEach(work);
      }

      private void hurt(LivingEntity e, float amount) {
         DamageSource s = p.damageSources().playerAttack(p);
         e.invulnerableTime = 0;
         e.hurt(s, held ? amount * 0.4F : amount);
      }

      private void push(LivingEntity e, Vec3 by) {
         double keep = 1 - e.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
         e.setDeltaMovement(e.getDeltaMovement().add(by.scale(Mth.clamp(keep, 0, 1))));
         e.hurtMarked = true;
      }

      private void give(Holder<MobEffect> what, int strongest) {
         p.addEffect(new MobEffectInstance(what, what == MobEffects.NIGHT_VISION ? Math.max(ticks, 260) : ticks, Math.min(strongest, (n - 1) / 3), true, false, true));
      }

      private void inflict(LivingEntity e, Holder<MobEffect> what, int strongest) {
         e.addEffect(new MobEffectInstance(what, ticks, Math.min(strongest, (n - 1) / 3)), p);
      }

      private void ring(Vec3 at, double r) {
         int count = (int)(14 + r * 7);
         for (int i = 0; i < count; i++) {
            double a = Math.PI * 2 * i / count;
            level.sendParticles(dust, at.x + Math.cos(a) * r, at.y - 0.6, at.z + Math.sin(a) * r, 1, 0, 0.05, 0, 0);
            level.sendParticles(dust, at.x + Math.cos(a) * r * 0.55, at.y - 0.5, at.z + Math.sin(a) * r * 0.55, 1, 0, 0.05, 0, 0);
         }
      }

      private void glow() {
         level.sendParticles(dust, p.getX(), p.getY() + 1, p.getZ(), held ? 4 : 28, 0.45, 0.7, 0.45, 0);
      }

      private void sound(net.minecraft.sounds.SoundEvent s, float volume, float pitch) {
         if (!held) {
            level.playSound(null, centre.x, centre.y, centre.z, s, net.minecraft.sounds.SoundSource.PLAYERS, volume, pitch);
         }
      }

      private void effect(String e) {
         if (dev.skyforge.ai.gear.Running.start(p, e, n, power.seconds(), power.radius(), targets)) {
            return;
         }
         switch (e) {
            case "shockwave" -> {
               each(t -> {
                  hurt(t, 2 + n * 1.4F);
                  Vec3 away = t.position().subtract(centre).multiply(1, 0, 1);
                  push(t, away.normalize().scale(0.3 + n * 0.12).add(0, 0.25 + n * 0.03, 0));
               });
               level.sendParticles(ParticleTypes.EXPLOSION, centre.x, centre.y, centre.z, 3, 1, 0.3, 1, 0);
               sound(ModContent.BOOM.get(), 1, 0.8F);
            }
            case "lightning" -> {
               List<LivingEntity> hit = targets.stream().limit(6).toList();
               hit.forEach(t -> {
                  bolt(t.position());
                  hurt(t, 3 + n * 1.8F);
               });
               if (hit.isEmpty() && !held) {
                  bolt(power.where().equals("aim") ? centre : p.position().add(p.getViewVector(1).multiply(1, 0, 1).normalize().scale(4)));
               }
            }
            case "explosion" -> {
               level.explode(p, null, null, centre, Math.min(5, 1 + n * 0.35F), false, Level.ExplosionInteraction.NONE);
               each(t -> hurt(t, 2 + n * 1.4F));
            }
            case "freeze" -> {
               each(t -> {
                  t.setTicksFrozen(t.getTicksRequiredToFreeze() + ticks * 2);
                  inflict(t, MobEffects.MOVEMENT_SLOWDOWN, 5);
                  t.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, ticks, 2 + n / 3), p);
                  hurt(t, n * 0.6F);
                  level.sendParticles(ParticleTypes.SNOWFLAKE, t.getX(), t.getY() + 1, t.getZ(), 14, 0.4, 0.6, 0.4, 0.02);
               });
               sound(SoundEvents.GLASS_BREAK, 1, 1.5F);
            }
            case "burn" -> {
               each(t -> {
                  t.igniteForSeconds(2 + n * 0.6F);
                  hurt(t, n * 0.5F);
                  level.sendParticles(ParticleTypes.FLAME, t.getX(), t.getY() + 1, t.getZ(), 14, 0.3, 0.6, 0.3, 0.03);
               });
               sound(SoundEvents.FIRECHARGE_USE, 1, 0.9F);
            }
            case "drain" -> each(t -> {
               float before = t.getHealth();
               hurt(t, n);
               p.heal(Math.max(0, before - t.getHealth()) * 0.5F);
               PowerSystem.broadcast(p, new BeamPayload(t.getBoundingBox().getCenter(), p.position().add(0, 1.1, 0), colour, 0.06F, false));
            });
            case "poison" -> each(t -> inflict(t, MobEffects.POISON, 3));
            case "wither" -> each(t -> inflict(t, MobEffects.WITHER, 2));
            case "weaken" -> each(t -> inflict(t, MobEffects.WEAKNESS, 3));
            case "blind" -> each(t -> {
               inflict(t, MobEffects.BLINDNESS, 0);
               if (t instanceof Mob m) {
                  m.setTarget(null);
               }
            });
            case "slow" -> each(t -> inflict(t, MobEffects.MOVEMENT_SLOWDOWN, 3));
            case "reveal" -> each(t -> inflict(t, MobEffects.GLOWING, 0));
            case "lift" -> each(t -> t.addEffect(new MobEffectInstance(MobEffects.LEVITATION, Math.min(ticks, 120), 1 + n / 3), p));
            case "pull" -> {
               Vec3 to = power.where().equals("aim") && foe == null ? centre : p.position();
               each(t -> push(t, to.subtract(t.position()).normalize().scale(0.4 + n * 0.12).add(0, 0.2, 0)));
            }
            case "push" -> each(t -> push(t, t.position().subtract(p.position()).multiply(1, 0, 1).normalize().scale(0.6 + n * 0.18).add(0, 0.35, 0)));
            case "missiles" -> missiles();
            case "heal" -> {
               p.heal(held ? n * 0.12F : 1 + n * 0.8F);
               level.sendParticles(ParticleTypes.HEART, p.getX(), p.getY() + 1.6, p.getZ(), held ? 1 : 5, 0.4, 0.3, 0.4, 0);
            }
            case "shield" -> {
               p.addEffect(new MobEffectInstance(MobEffects.ABSORPTION, Math.max(ticks, 60), Math.min(4, n / 2), true, false, true));
               glow();
               sound(SoundEvents.BEACON_POWER_SELECT, 0.8F, 1.6F);
            }
            case "regeneration" -> give(MobEffects.REGENERATION, 2);
            case "speed" -> give(MobEffects.MOVEMENT_SPEED, 4);
            case "haste" -> give(MobEffects.DIG_SPEED, 3);
            case "strength" -> give(MobEffects.DAMAGE_BOOST, 2);
            case "resistance" -> {
               give(MobEffects.DAMAGE_RESISTANCE, 2);
               glow();
            }
            case "high_jump" -> give(MobEffects.JUMP, 4);
            case "invisible" -> give(MobEffects.INVISIBILITY, 0);
            case "night_vision" -> give(MobEffects.NIGHT_VISION, 0);
            case "water_breathing" -> give(MobEffects.WATER_BREATHING, 0);
            case "fireproof" -> {
               give(MobEffects.FIRE_RESISTANCE, 0);
               p.clearFire();
            }
            case "slow_fall" -> give(MobEffects.SLOW_FALLING, 0);
            case "blink" -> blink();
            case "dash" -> {
               Vec3 way = p.getViewVector(1).scale(0.8 + n * 0.22);
               p.setDeltaMovement(p.getDeltaMovement().add(way));
               p.fallDistance = 0;
               p.connection.send(new ClientboundSetEntityMotionPacket(p));
               glow();
               sound(ModContent.THRUSTER_START.get(), 1, 1.3F);
            }
            case "repair" -> {
               for (var slot : SuitHelper.ARMOR) {
                  ItemStack s = p.getItemBySlot(slot);
                  if (s.isDamaged()) {
                     s.setDamageValue(Math.max(0, s.getDamageValue() - (held ? Math.max(1, n / 3) : n * 6)));
                  }
               }
            }
            case "recharge" -> {
               Suit suit = SuitHelper.active(p);
               SuitData d = PowerSystem.data(p);
               int cap = SuitHelper.capacity(p, suit);
               // a flat top-up, less than a free ride: it can't pay for itself on a key press
               d.setEnergy(suit, d.energy(suit, cap) + (held ? n * 4 : power.trigger().equals("key") ? 0 : n * 30), cap);
            }
            case "cool" -> PowerSystem.data(p).heat = Math.max(0, PowerSystem.data(p).heat - (held ? n : n * 8));
            case "magnet" -> level.getEntitiesOfClass(ItemEntity.class, p.getBoundingBox().inflate(power.radius()), k -> !k.hasPickUpDelay())
               .forEach(k -> k.setDeltaMovement(p.position().add(0, 0.6, 0).subtract(k.position()).normalize().scale(0.45)));
            case "deflect" -> level.getEntitiesOfClass(Projectile.class, p.getBoundingBox().inflate(Math.min(power.radius(), 8)), k -> k.getOwner() != p).forEach(k -> {
               k.setDeltaMovement(k.position().subtract(p.position().add(0, 1, 0)).normalize().scale(Math.max(0.6, k.getDeltaMovement().length())));
               k.hurtMarked = true;
               level.sendParticles(dust, k.getX(), k.getY(), k.getZ(), 10, 0.1, 0.1, 0.1, 0);
            });
            case "guardian" -> level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(power.radius()),
               t -> Weapons.isTarget(p, t) && (t instanceof Enemy || t == foe) && p.hasLineOfSight(t))
               .stream().sorted(Comparator.comparingDouble(p::distanceToSqr)).limit(1 + n / 4).forEach(t -> {
                  hurt(t, 1 + n);
                  PowerSystem.broadcast(p, new BeamPayload(p.position().add(0, 1.9, 0), t.getBoundingBox().getCenter(), colour, 0.06F, true));
               });
            case "mine" -> mine();
            case "grow" -> {
               int r = Math.min(power.radius(), 5);
               for (BlockPos at : BlockPos.betweenClosed(p.blockPosition().offset(-r, -1, -r), p.blockPosition().offset(r, 1, r))) {
                  if (level.random.nextInt(12) < n) {
                     BoneMealItem.growCrop(new ItemStack(Items.BONE_MEAL), level, at.immutable());
                  }
               }
               glow();
            }
            default -> {
            }
         }
      }

      private void bolt(Vec3 at) {
         LightningBolt b = EntityType.LIGHTNING_BOLT.create(level);
         if (b != null) {
            b.moveTo(at);
            b.setVisualOnly(true);
            level.addFreshEntity(b);
         }
      }

      private void missiles() {
         int count = held ? 1 : Mth.clamp(1 + n / 2, 1, 6);
         List<LivingEntity> targets = this.targets;
         if (targets.isEmpty() && foe == null) {   // nobody under the crosshair: whoever is in front and in sight
            Vec3 ahead = p.getViewVector(1);
            targets = level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(40), t -> t instanceof Enemy && Weapons.isTarget(p, t)
               && t.getBoundingBox().getCenter().subtract(p.getEyePosition()).normalize().dot(ahead) > 0.75 && p.hasLineOfSight(t))
               .stream().sorted(Comparator.comparingDouble(p::distanceToSqr)).limit(6).toList();
         }
         for (int i = 0; i < count; i++) {
            LivingEntity at = targets.isEmpty() ? foe : targets.get(i % targets.size());
            MissileEntity m = new MissileEntity(level, p, 3 + n * 0.7F, 1.4F);
            double side = (i % 2 == 0 ? 1 : -1) * (0.4 + i * 0.12);
            Vec3 look = p.getViewVector(1), right = Vec3.directionFromRotation(0, p.getYRot() + 90);
            m.setPos(p.getEyePosition().add(right.scale(side)).add(0, 0.3, 0));
            m.setDeltaMovement(look.add(right.scale(side * 0.2)).add(0, 0.25, 0).normalize().scale(1.1));
            m.setTarget(at);
            level.addFreshEntity(m);
         }
         sound(ModContent.MISSILE.get(), 1, 1);
      }

      private void blink() {
         double range = 4 + n * 2.5;
         BlockHitResult hit = level.clip(new ClipContext(p.getEyePosition(), p.getEyePosition().add(p.getViewVector(1).scale(range)),
            ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
         Vec3 from = p.position(), way = hit.getLocation().subtract(p.getEyePosition());
         for (double k = 1; k > 0.1; k -= 0.1) {
            Vec3 to = from.add(way.scale(k));
            if (level.noCollision(p, p.getBoundingBox().move(to.subtract(from))) && level.getWorldBorder().isWithinBounds(to.x, to.z)) {
               glow();
               p.teleportTo(to.x, to.y, to.z);
               p.fallDistance = 0;
               glow();
               level.playSound(null, p.blockPosition(), SoundEvents.ENDERMAN_TELEPORT, net.minecraft.sounds.SoundSource.PLAYERS, 0.8F, 1.3F);
               return;
            }
         }
      }

      private void mine() {
         if (held || !(look(6) instanceof BlockHitResult hit) || hit.getType() == HitResult.Type.MISS) {
            return;
         }
         int r = n >= 8 ? 2 : 1;
         for (BlockPos at : BlockPos.betweenClosed(hit.getBlockPos().offset(-r, -r, -r), hit.getBlockPos().offset(r, r, r))) {
            BlockState s = level.getBlockState(at);
            float hard = s.getDestroySpeed(level, at);
            if (!s.isAir() && hard >= 0 && hard <= 5 + n * 5 && !s.hasBlockEntity() && p.mayInteract(level, at)) {
               dev.skyforge.ai.gear.Running.breakBlock(p, at.immutable());
            }
         }
         sound(ModContent.BOOM.get(), 0.7F, 1.3F);
      }
   }
}
