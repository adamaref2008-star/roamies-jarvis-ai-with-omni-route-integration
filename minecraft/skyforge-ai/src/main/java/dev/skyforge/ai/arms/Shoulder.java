package dev.skyforge.ai.arms;

import dev.skyforge.ai.mixin.WeaponCalls;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.MissileEntity;
import dev.skyforge.weapon.Weapons;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.phys.Vec3;

/**
 * The weapon on the shoulder. It looks after itself: it goes for whatever is locked, or else for the nearest hostile creature in sight. It never picks a player by
 * itself, only one the wearer has locked. All of it is decided here; the machinery on the shoulder only follows.
 */
public final class Shoulder {
   public enum Kind {
      NONE("None", "Nothing on your shoulders.", 0, 0, 0, 0),
      MISSILES("Missile racks", "Six tubes a side. They open when you lock on or launch.", 0, 0, 0, 0),
      BLASTER("Blaster", "Quick single shots at what comes near.", 0.0405F, 11, 3, 16),
      CANNON("Cannon", "Slow and heavy. Throws things back.", 0.0415F, 50, 12, 70),
      TURRET("Energy turret", "Three turning barrels, short bursts.", 0.0425F, 3, 1.5F, 6),
      INTERCEPTOR("Interceptor", "Shoots arrows and fireballs out of the air.", 0.0435F, 9, 0, 30);

      public final String label, about;
      final float mark, damage, cost;
      final int wait;

      Kind(String label, String about, float mark, int wait, float damage, float cost) {
         this.label = label;
         this.about = about;
         this.mark = mark;
         this.wait = wait;
         this.damage = damage;
         this.cost = cost;
      }

      /** Which one fired a line of this width, or null. */
      public static Kind of(float width) {
         for (Kind k : values()) {
            if (k.mark > 0 && Math.abs(width - k.mark) < 2.0E-4F) {
               return k;
            }
         }
         return null;
      }

      /** The one somebody means, or null. */
      public static Kind named(String what) {
         String w = what.toLowerCase(java.util.Locale.ROOT);
         return w.contains("missile") || w.contains("rocket") ? MISSILES : w.contains("turret") ? TURRET : w.contains("intercept") || w.contains("defen") ? INTERCEPTOR
            : w.contains("cannon") ? CANNON : w.contains("blaster") ? BLASTER : w.contains("none") || w.contains("off") ? NONE : null;
      }
   }

   private static final Map<UUID, Integer> REST = new HashMap<>();

   private Shoulder() {
   }

   static void forget(UUID who) {
      REST.remove(who);
   }

   static void tick(ServerPlayer p) {
      Kind k = Kind.values()[Guns.shoulder(p)];
      if (k.mark == 0 || p.isSpectator()) {
         return;
      }
      int rest = REST.getOrDefault(p.getUUID(), 0);
      if (rest > 0) {
         REST.put(p.getUUID(), rest - 1);
         return;
      }
      Suit suit = SuitHelper.active(p);
      SuitData d = PowerSystem.data(p);
      if (suit == null || !SuitHelper.hasWeapons(p) || d.overheated || d.deploying != null || d.form == NanoForm.PODS) {
         return;
      }
      int cap = SuitHelper.capacity(p, suit);
      if (d.energy(suit, cap) < cap * 0.08F) {                     // the rest is for flying home
         return;
      }
      Vec3 from = from(p, 1);
      if (k == Kind.INTERCEPTOR) {
         Projectile shot = coming(p, from);
         if (shot != null && d.spend(suit, k.cost, cap)) {
            Vec3 at = shot.getBoundingBox().getCenter();
            shot.discard();
            p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, 10, 0.1, 0.1, 0.1, 0.3);
            fired(p, k, from, at, suit, 1.9F);
         } else {
            REST.put(p.getUUID(), 1);
         }
         return;
      }
      LivingEntity foe = foe(p, d, from, k == Kind.CANNON ? 30 : 22);
      if (foe == null) {
         REST.put(p.getUUID(), 6);
         return;
      }
      if (!d.spend(suit, k.cost, cap)) {
         return;
      }
      Vec3 at = foe.getBoundingBox().getCenter();
      foe.invulnerableTime = 0;
      foe.hurt(p.damageSources().playerAttack(p), WeaponCalls.ai$boost(p, k.damage));
      if (k == Kind.CANNON) {
         Guns.throwBack(foe, at.subtract(from), 1);
      }
      d.heat += k == Kind.CANNON ? 6 : k == Kind.TURRET ? 0.7F : 1.5F;
      fired(p, k, from, at, suit, k == Kind.CANNON ? 0.55F : k == Kind.TURRET ? 2 : 1.7F);
      if (k == Kind.TURRET && p.tickCount % 90 > 60) {
         REST.put(p.getUUID(), 30);                                // lets its barrels cool
      }
   }

   private static void fired(ServerPlayer p, Kind k, Vec3 from, Vec3 at, Suit suit, float pitch) {
      REST.put(p.getUUID(), k.wait - 1);
      PowerSystem.broadcast(p, new BeamPayload(from, at, WeaponCalls.ai$color(suit), k.mark, true));
      PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), k == Kind.CANNON ? 1 : 0.45F, pitch);
   }

   /** The top of the shoulder on the side that doesn't hold the blaster. */
   public static Vec3 from(LivingEntity e, float partial) {
      float yaw = net.minecraft.util.Mth.rotLerp(partial, e.yBodyRotO, e.yBodyRot);
      return e.getPosition(partial).add(Vec3.directionFromRotation(0, yaw + (SuitHelper.leftHanded(e) ? 90 : -90)).scale(0.48 * e.getScale())).add(0, e.getBbHeight() * 1.02, 0);
   }

   private static LivingEntity foe(ServerPlayer p, SuitData d, Vec3 from, double far) {
      if (p.level().getEntity(d.targetId) instanceof LivingEntity l && Weapons.isTarget(p, l) && !(l instanceof Player && !p.canHarmPlayer((Player)l)) && l.distanceToSqr(p) < far * far && p.hasLineOfSight(l)) {
         return l;
      }
      LivingEntity best = null;
      for (LivingEntity l : p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(16), l -> l instanceof Enemy && Weapons.isTarget(p, l))) {
         boolean cross = l instanceof Mob m && m.getTarget() == p;
         if (l instanceof net.minecraft.world.entity.NeutralMob && !cross || l instanceof net.minecraft.world.entity.monster.EnderMan && !cross) {
            continue;                                                 // nobody wants a fight picked for them
         }
         if ((best == null || l.distanceToSqr(p) < best.distanceToSqr(p)) && p.hasLineOfSight(l)) {
            best = l;
         }
      }
      return best;
   }

   /** Something flying at the wearer that they didn't send off themselves. */
   private static Projectile coming(ServerPlayer p, Vec3 from) {
      for (Entity e : p.serverLevel().getEntities(p, p.getBoundingBox().inflate(8), e -> e instanceof Projectile)) {
         Projectile s = (Projectile)e;
         Vec3 way = s.getDeltaMovement(), gap = p.getBoundingBox().getCenter().subtract(s.position());
         boolean thrown = s instanceof net.minecraft.world.entity.projectile.AbstractArrow || s instanceof net.minecraft.world.entity.projectile.AbstractHurtingProjectile || s instanceof MissileEntity
            || s instanceof net.minecraft.world.entity.projectile.ShulkerBullet || s instanceof net.minecraft.world.entity.projectile.LlamaSpit;
         if (thrown && s.getOwner() != p && way.lengthSqr() > 0.02 && way.normalize().dot(gap.normalize()) > 0.4) {
            return s;
         }
      }
      return null;
   }
}
