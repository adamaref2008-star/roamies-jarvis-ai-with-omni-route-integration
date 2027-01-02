package dev.skyforge.ai.arms;

import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.mixin.WeaponCalls;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.AttackEntityEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/**
 * Fighting with the blades a nano arm can grow. The blow itself is the game's own, at the moment it is struck; what is added here is what each strike of a chain is worth,
 * and what a guard, a guard at the right moment, and a strike out of a full guard do.
 */
public final class Blades {
   private static final ResourceLocation EDGE = ResourceLocation.fromNamespaceAndPath("skyforge", "energy_blade");
   private static final Map<UUID, Blades> ALL = new HashMap<>();
   /** How many ticks after it goes up a guard throws a blow back instead of only taking it. */
   private static final int KEEN = 7;

   private final Combo combo = new Combo();
   private boolean swung, guarding;
   private int lastSwing, struck = -1;
   private long up = -1000, open = -1000, counter = -1;
   private Combo.Cut hitting;

   private Blades() {
   }

   private static Blades of(ServerPlayer p) {
      return ALL.computeIfAbsent(p.getUUID(), k -> new Blades());
   }

   static void forget(UUID who) {
      ALL.remove(who);
   }

   static void register() {
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            edge(p);
            if (Guns.blade(p)) {
               of(p).tick(p);
            } else {
               ALL.remove(p.getUUID());
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((AttackEntityEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && armed(p)) {
            of(p).strikes(p, e);
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingIncomingDamageEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && Guns.blade(p)) {
            of(p).block(p, e);
         }
         if (!e.isCanceled() && e.getSource().getDirectEntity() instanceof ServerPlayer p && ALL.get(p.getUUID()) instanceof Blades b && b.hitting != null && Guns.blade(p)) {
            b.lands(p, e);
         }
      });
   }

   private static boolean armed(ServerPlayer p) {
      return Guns.blade(p) && p.getMainHandItem().isEmpty();
   }

   private static boolean full(SuitData d) {
      return d.firing && d.chargeTicks >= Combo.FULL;
   }

   private static boolean falling(ServerPlayer p, SuitData d) {
      return !d.flying && !p.onGround() && !p.isInWater() && !p.onClimbable();
   }

   private static boolean racing(SuitData d) {
      return d.flying && d.boosting;
   }

   private static boolean pay(ServerPlayer p, float power) {
      Suit suit = SuitHelper.active(p);
      return PowerSystem.data(p).spend(suit, power * Guns.build(p).cost(), SuitHelper.capacity(p, suit));
   }

   /** The blade cuts through the hand that carries it: nothing else may be in it, and with an empty core it only stings. */
   private static void edge(ServerPlayer p) {
      Gun g = armed(p) ? Guns.of(p) : null;
      Suit suit = SuitHelper.active(p);
      boolean lit = g != null && PowerSystem.data(p).energy(suit, SuitHelper.capacity(p, suit)) > 14;
      double hurt = g == null ? 0 : !lit ? 3 : (g == Gun.TWIN ? 6 : g == Gun.WARD ? 8 : 9) * Guns.build(p).hurt(), reach = g == null ? 0 : g == Gun.TWIN ? 0.5 : g == Gun.WARD ? 0.8 : 1.2;
      give(p, Attributes.ATTACK_DAMAGE, hurt);
      give(p, Attributes.ENTITY_INTERACTION_RANGE, reach);
   }

   private static void give(ServerPlayer p, net.minecraft.core.Holder<net.minecraft.world.entity.ai.attributes.Attribute> what, double want) {
      var it = p.getAttribute(what);
      if (it == null) {
         return;
      }
      var now = it.getModifier(EDGE);
      if ((now == null ? 0 : now.amount()) != want) {
         it.removeModifier(EDGE);
         if (want > 0) {
            it.addTransientModifier(new AttributeModifier(EDGE, want, AttributeModifier.Operation.ADD_VALUE));
         }
      }
   }

   private void tick(ServerPlayer p) {
      SuitData d = PowerSystem.data(p);
      long now = p.level().getGameTime();
      hitting = null;
      boolean guard = d.firing && !d.overheated;
      if (guard && !guarding) {
         open = now - up > 14 ? now : -1000;                               // drumming on the key doesn't make every moment the right one
         up = now;
      }
      guarding = guard;
      boolean fresh = p.swinging && (!swung || p.swingTime < lastSwing);
      swung = p.swinging;
      lastSwing = p.swingTime;
      if (fresh && p.getMainHandItem().isEmpty()) {
         swing(p, d, now);
      }
      struck = -1;
   }

   /** An arm went out, whether or not anything was in front of it. */
   private void swing(ServerPlayer p, SuitData d, long now) {
      Gun g = Guns.of(p);
      boolean full = full(d);
      Combo.Cut c = combo.swing(g, now, full, falling(p, d), racing(d));
      if (full) {
         d.chargeTicks = 0;
      }
      if (c == Combo.Cut.ROUND) {
         if (pay(p, 90)) {
            wide(p, c, 4.2, -1, 1);
            PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_SWEEP, 1.2F, 0.6F);
         }
      } else if (c == Combo.Cut.DIVE) {
         wide(p, c, 2.6, 0.2, 0.5F);
      } else if (Combo.last(g, c)) {
         if (c == Combo.Cut.THRUST) {                                      // the light runs on past the point
            wide(p, c, 5.5, 0.965, 0.7F);
         } else {
            wide(p, c, 3.8, 0.35, 0.7F);
         }
      }
   }

   /** Everyone within reach and within that angle of the view, except whoever the blow itself already struck. */
   private void wide(ServerPlayer p, Combo.Cut c, double reach, double ahead, float share) {
      Vec3 eye = p.getEyePosition(), look = p.getViewVector(1);
      float hurt = WeaponCalls.ai$boost(p, (float)p.getAttributeValue(Attributes.ATTACK_DAMAGE) * c.hurt * share * answer(p));
      for (LivingEntity e : p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(reach), k -> k.getId() != struck && Weapons.isTarget(p, k))) {
         Vec3 to = e.getBoundingBox().getCenter().subtract(eye);
         if (to.length() - e.getBbWidth() / 2 > reach || ahead > -1 && to.normalize().dot(look) < ahead || !p.hasLineOfSight(e)) {
            continue;
         }
         if (e.hurt(p.damageSources().playerAttack(p), hurt)) {
            shove(e, to, c);
         }
      }
   }

   /** The game is about to strike somebody. */
   private void strikes(ServerPlayer p, AttackEntityEvent e) {
      SuitData d = PowerSystem.data(p);
      if (full(d)) {                                                        // that one goes all the way round, in a moment
         e.setCanceled(true);
         return;
      }
      pay(p, 14);
      hitting = combo.peek(Guns.of(p), p.level().getGameTime(), false, falling(p, d), racing(d));
      struck = e.getTarget().getId();
   }

   /** Twice as hard straight after throwing a blow back. */
   private float answer(ServerPlayer p) {
      if (counter < p.level().getGameTime()) {
         return 1;
      }
      counter = -1;
      PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_CRIT, 1, 0.8F);
      return 2;
   }

   private void lands(ServerPlayer p, LivingIncomingDamageEvent e) {
      Combo.Cut c = hitting;
      hitting = null;
      float more = c.hurt * answer(p);
      if (c == Combo.Cut.DIVE) {
         more += Math.min(1.2F, p.fallDistance * 0.12F);
         p.fallDistance = 0;                                                // the blow takes the fall
      } else if (c == Combo.Cut.THRUST && racing(PowerSystem.data(p))) {
         more += (float)Math.min(1.5, p.getDeltaMovement().length() * 0.8);
      }
      if (Guns.build(p).has(Parts.ODD)) {
         more *= 0.7F + p.getRandom().nextFloat() * 0.95F;
      }
      e.setAmount(e.getAmount() * more);
      shove(e.getEntity(), e.getEntity().position().subtract(p.position()), c);
      if (c == Combo.Cut.BASH) {
         e.getEntity().addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 30, 3, false, false), p);
         PowerSystem.sound(p, SoundEvents.SHIELD_BLOCK, 1, 0.8F);
      }
   }

   private static void shove(LivingEntity e, Vec3 way, Combo.Cut c) {
      Guns.throwBack(e, way, c.push);
      double give = 1 - e.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
      if (c.lift > 0 && give > 0) {
         Vec3 v = e.getDeltaMovement();
         e.setDeltaMovement(v.x, Math.max(v.y, c.lift * give), v.z);
         e.hurtMarked = e.hasImpulse = true;
      }
   }

   /** Held across the body, the blade catches most of what comes from in front; a shield nearly all of it. Put up just in time, it throws the blow back. */
   private void block(ServerPlayer p, LivingIncomingDamageEvent e) {
      var source = e.getSource();
      if (source.is(DamageTypeTags.BYPASSES_ARMOR) || source.getSourcePosition() == null) {
         return;
      }
      SuitData d = PowerSystem.data(p);
      boolean shield = Guns.of(p) == Gun.WARD;
      Vec3 from = source.getSourcePosition().subtract(p.position());
      if (!d.firing || d.overheated || from.multiply(1, 0, 1).normalize().dot(Vec3.directionFromRotation(0, p.getYHeadRot())) < (shield ? -0.05 : 0.25) || !pay(p, shield ? 12 : 18)) {
         return;
      }
      long now = p.level().getGameTime();
      Vec3 at = p.getEyePosition().add(from.normalize().scale(0.8)).add(0, -0.35, 0);
      if (now - open <= KEEN) {
         e.setCanceled(true);
         open = -1000;
         counter = now + 40;
         Entity by = source.getEntity();
         if (by instanceof LivingEntity l && by.distanceTo(p) < 6) {
            Guns.throwBack(l, from, 0.9F);
            l.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 40, 3, false, false), p);
            l.addEffect(new MobEffectInstance(MobEffects.WEAKNESS, 40, 1, false, false), p);
         }
         JsonObject o = new JsonObject();
         o.addProperty("t", "parry");
         o.addProperty("id", p.getId());
         Forge.show(p, o);
         p.serverLevel().sendParticles(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 26, 0.2, 0.25, 0.2, 0.6);
         PowerSystem.sound(p, SoundEvents.ANVIL_LAND, 0.35F, 1.9F);
         return;
      }
      e.setAmount(e.getAmount() * (shield ? 0.12F : 0.35F));
      p.serverLevel().sendParticles(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 14, 0.15, 0.2, 0.15, 0.4);
      PowerSystem.sound(p, SoundEvents.SHIELD_BLOCK, 0.9F, shield ? 1.4F : 1.7F);
   }
}
