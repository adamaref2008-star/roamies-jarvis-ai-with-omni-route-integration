package dev.skyforge.ai.arms;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.Predicate;
import java.util.function.Supplier;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.weapon.Weapons;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/** Finds what a weapon is pointed at, and for the guided ones turns the shot a little towards it. */
public final class Aim {
   /** How far off the crosshair something may be: to be marked, and to be steered at. */
   public static final double CONE = 7;
   private static final Map<UUID, long[]> SEEN = new HashMap<>();

   private Aim() {
   }

   static void forget(UUID who) {
      SEEN.remove(who);
   }

   /** The living thing nearest to the crosshair, if it can be seen from here. */
   public static LivingEntity find(Player p, double range, double cone, Predicate<LivingEntity> good) {
      Vec3 eye = p.getEyePosition(), look = p.getViewVector(1);
      LivingEntity best = null;
      double least = Math.cos(cone * Mth.DEG_TO_RAD);
      for (LivingEntity e : p.level().getEntitiesOfClass(LivingEntity.class, new AABB(eye, eye.add(look.scale(range))).inflate(range * 0.12 + 1), k -> k != p && k.isAlive() && good.test(k))) {
         Vec3 to = e.getBoundingBox().getCenter().subtract(eye);
         double far = to.length(), near = far < 0.01 ? 1 : to.dot(look) / far;
         if (far <= range && near > least && p.hasLineOfSight(e)) {
            least = near;
            best = e;
         }
      }
      return best;
   }

   private static LivingEntity target(ServerPlayer p, double range) {
      Predicate<LivingEntity> good = k -> !(k instanceof Player) && Weapons.isTarget(p, k);
      int lock = PowerSystem.data(p).targetId;                             // the suit's own lock comes first
      if (lock != -1 && p.level().getEntity(lock) instanceof LivingEntity e && good.test(e) && e.distanceTo(p) < range) {
         Vec3 to = e.getBoundingBox().getCenter().subtract(p.getEyePosition()).normalize();
         if (to.dot(p.getViewVector(1)) > Math.cos(CONE * 2 * Mth.DEG_TO_RAD) && p.hasLineOfSight(e)) {
            return e;
         }
      }
      long now = p.level().getGameTime();
      long[] was = SEEN.get(p.getUUID());
      if (was == null || now - was[0] > 4 || now < was[0]) {               // looked for now and then, not for every shot
         LivingEntity e = find(p, range, CONE, good);
         SEEN.put(p.getUUID(), was = new long[]{now, e == null ? -1 : e.getId()});
      }
      return was[1] >= 0 && p.level().getEntity((int)was[1]) instanceof LivingEntity e && e.isAlive() ? e : null;
   }

   /** Fires with the eyes turned: {@code yaw} degrees to the side, and for a guided weapon towards what it has found. They are back where they were before anyone could know. */
   static <T> T with(ServerPlayer p, Parts.Build b, double range, float yaw, Supplier<T> shot) {
      LivingEntity to = b.has(Parts.GUIDE) ? target(p, Math.min(64, range)) : null;
      if (to == null && yaw == 0) {
         return shot.get();
      }
      float x = p.getXRot(), y = p.getYRot(), head = p.yHeadRot;
      try {
         float wantY = y, wantX = x;
         if (to != null) {
            Vec3 way = to.getBoundingBox().getCenter().subtract(p.getEyePosition());
            wantY = y + Mth.wrapDegrees((float)(Mth.atan2(way.z, way.x) * Mth.RAD_TO_DEG) - 90 - y);
            wantX = (float)-(Mth.atan2(way.y, way.horizontalDistance()) * Mth.RAD_TO_DEG);
         }
         p.setYRot(wantY + yaw);
         p.yHeadRot = wantY + yaw;
         p.setXRot(wantX);
         return shot.get();
      } finally {
         p.setXRot(x);
         p.setYRot(y);
         p.yHeadRot = head;
      }
   }
}
