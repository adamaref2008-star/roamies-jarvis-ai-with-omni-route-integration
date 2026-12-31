package dev.skyforge.ai.motion;

import dev.skyforge.client.Fx;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.ai.mixin.Shake;
import dev.skyforge.net.Action;
import dev.skyforge.net.PosePayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** Flying into things: what bounces, how long the flyer is out of control, and the noise it makes. */
public final class Crash {
   /** Speed lost in one tick, in blocks: below the first is only a scrape, above the second is a tumble. */
   private static final double KNOCK = 0.36, TUMBLE = 0.9;
   private static int stun;

   private Crash() {
   }

   public static boolean stunned() {
      return stun > 0;
   }

   /** The jets cut out for half a second. Not a tumble: the flyer keeps their pose and sinks. */
   public static void cough() {
      stun = Math.max(stun, 12);
   }

   public static void clear() {
      stun = 0;
   }

   /** Called right after the flight step moved the player. Returns the bounce, or null if nothing was hit hard. */
   public static Vec3 hit(LocalPlayer p, Vec3 v) {
      PosePayload pose = ClientState.POSES.get(p.getId());
      boolean boosting = pose != null && pose.boosting();
      Vec3 lost = Vec3.ZERO;
      if (p.horizontalCollision || p.verticalCollision) {
         lost = v.subtract(p.getX() - p.xo, p.getY() - p.yo, p.getZ() - p.zo);
         // coming down on the feet is a landing
         if (!boosting && p.verticalCollisionBelow && -lost.y > lost.horizontalDistance()) {
            return null;
         }
      } else if (boosting && v.length() > 1) {
         for (Entity e : p.level().getEntities(p, p.getBoundingBox().inflate(0.2), e -> e instanceof LivingEntity && e.isAlive() && e.isPickable() && e.getBbWidth() >= 0.6F)) {
            lost = v.scale(0.9);
            break;
         }
      }
      double impact = lost.length();
      if (impact < KNOCK) {
         return null;
      }
      float power = impact < TUMBLE ? 0 : (float)Math.min(1, 0.2 + (impact - TUMBLE) / 2.2);
      stun = power == 0 ? 10 : 20 + Math.round(power * 12);
      Vec3 slide = v.subtract(lost);
      Vec3 back = slide.scale(0.55).subtract(lost.normalize().scale(Math.min(0.75, 0.16 + impact * 0.22)));
      if (Math.abs(lost.y) < lost.horizontalDistance()) {
         back = back.add(0, 0.12 + power * 0.22, 0);
      }
      show(p, lost.normalize(), power, stun);
      return back;
   }

   /** One tick of falling about. */
   public static Vec3 fall(LocalPlayer p, Vec3 v) {
      stun--;
      boolean catching = stun < 6;
      v = catching ? v.scale(0.72) : v.multiply(0.95, 0.97, 0.95).add(0, -0.052, 0);
      p.setDeltaMovement(v);
      p.move(MoverType.SELF, v);
      double pace = v.length();
      if (p.horizontalCollision) {
         v = new Vec3(p.getX() - p.xo, v.y, p.getZ() - p.zo).subtract(v.x * 0.3, 0, v.z * 0.3);
      }
      if (p.verticalCollision) {
         v = new Vec3(v.x * 0.8, Math.abs(v.y) > 0.3 ? -v.y * 0.4 : 0, v.z * 0.8);
      }
      if ((p.horizontalCollision || p.verticalCollision) && pace > 0.3) {
         sparks(p, p.position().add(0, 0.3, 0), 8);
         if (p.tickCount % 3 == 0) {
            sound(p, SoundEvents.ANVIL_PLACE, 0.35F, 1.5F);
         }
      }
      if (p.tickCount % 2 == 0) {
         Puffs.add(p.position().add(0, 1, 0), new Vec3(0, 0.03, 0), 0.01F, 0.16F, 0.6F, 30, 0, 0.1F, 0.55F);
      }
      if (stun == 5 && !p.onGround()) {
         sound(p, ModContent.THRUSTER_START.get(), 0.9F, 0.8F);
      }
      p.setDeltaMovement(v);
      p.fallDistance = 0;
      if (stun == 0 && p.onGround()) {
         FlightController.send(Action.TOGGLE_FLIGHT, PowerSystem.LAND);
      }
      return v;
   }

   /** What everyone sees and hears. */
   static void show(Player p, Vec3 into, float power, int ticks) {
      Motion.of(p).flight.crash(power, ticks, p.getRandom().nextBoolean() ? 1 : -1);
      Vec3 at = p.position().add(0, p.getBbHeight() * 0.55, 0).add(into.scale(0.5));
      sparks(p, at, 14 + (int)(power * 40));
      sound(p, SoundEvents.ANVIL_LAND, 0.5F + power * 0.5F, 0.75F - power * 0.2F);
      sound(p, ModContent.SPARK.get(), 0.8F, 0.8F);
      if (power > 0) {
         sound(p, ModContent.SHUTDOWN.get(), 0.7F, 1.3F);
         Shots.ring(at, into, 0xFFC080, 0.4F, 1.2F + power * 2.4F, 9);
         for (int i = 0; i < 10; i++) {
            Puffs.add(at, Vec3.ZERO, 0.13F, 0.25F, 0.8F, 22, 0, 0.75F, 0.5F);
         }
      }
      if (p instanceof LocalPlayer) {
         Shake.ai$shake(0.7F + power * 1.5F);
      }
   }

   private static void sparks(Player p, Vec3 at, int n) {
      var r = p.getRandom();
      for (int i = 0; i < n; i++) {
         p.level().addParticle(i % 3 == 0 ? ParticleTypes.CRIT : ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, r.nextGaussian() * 0.6, r.nextGaussian() * 0.6, r.nextGaussian() * 0.6);
      }
   }

   private static void sound(Player p, net.minecraft.sounds.SoundEvent s, float volume, float pitch) {
      p.level().playLocalSound(p.getX(), p.getY(), p.getZ(), s, SoundSource.PLAYERS, volume, pitch, false);
   }

   /** Jets cough while tumbling and roar as they catch. */
   static void jets(Player p, Flight f) {
      if (f.crashing()) {
         Fx.State s = Fx.of(p);
         s.throttle = p == net.minecraft.client.Minecraft.getInstance().player && stun < 6 ? 1.1F : p.tickCount % 5 < 2 ? 0.45F : 0.03F;
      }
   }
}
