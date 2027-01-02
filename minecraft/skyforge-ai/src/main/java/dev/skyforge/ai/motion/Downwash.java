package dev.skyforge.ai.motion;

import dev.skyforge.ai.heart.Jets;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.client.Fx;
import dev.skyforge.client.SuitRender;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/**
 * What hovering jets do to whatever is under them: three arms of dust or mist winding outwards, rings of light running over
 * the ground, drops and chips that lift off and circle. And the low plasma of a suit that catches itself in an emergency.
 */
public final class Downwash {
   private static final int[] PLASMA = {0xFFFFFF, 0xC9B4FF, 0x7A5CFF, 0x2A1C9C};
   private static final int VIOLET = 0x8A6BFF;
   /** How long the emergency jets still burn for each of them, and how fast they were going down. */
   private static final Map<Integer, float[]> CATCH = new HashMap<>();

   private Downwash() {
   }

   static void clear() {
      CATCH.clear();
   }

   /** The colour of emergency jets, or -1 when this one isn't using them. */
   public static int flame(LivingEntity e) {
      float[] c = CATCH.get(e.getId());
      return c != null && c[0] > 0 ? VIOLET : -1;
   }

   static void tick(Minecraft mc) {
      CATCH.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         if (p.distanceToSqr(mc.player) > 64 * 64 || p.isInvisible()) {
            continue;
         }
         caught(mc, p);
         if (FlightController.flying(p)) {
            hover(mc, p);
         }
      }
   }

   private static BlockHitResult below(Player p, double far) {
      Vec3 from = p.position().add(0, 0.1, 0);
      return p.level().clip(new ClipContext(from, from.add(0, -far, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, p));
   }

   // ---- hanging in the air ----

   private static void hover(Minecraft mc, Player p) {
      double dx = p.getX() - p.xo, dz = p.getZ() - p.zo, pace = Math.sqrt(dx * dx + dz * dz);
      if (pace > 0.4) {
         return;
      }
      BlockHitResult hit = below(p, 7);
      if (hit.getType() == HitResult.Type.MISS) {
         return;
      }
      boolean wet = !mc.level.getFluidState(hit.getBlockPos()).isEmpty();
      double top = hit.getLocation().y;
      float near = 1 - (float)Math.max(0, p.getY() - top) / 7, calm = 1 - (float)pace / 0.4F, k = near * calm;
      if (k < 0.08F) {
         return;
      }
      var dice = mc.level.random;
      int t = p.tickCount, glow = glow(p);
      Vec3 mid = new Vec3(p.getX(), top, p.getZ());
      // three arms winding outwards: every puff leaves along the spin, so the whole skirt turns
      for (int arm = 0; arm < 3; arm++) {
         double a = t * 0.21 + arm * Mth.TWO_PI / 3, r = 0.55 + 0.35 * near;
         Vec3 out = new Vec3(Math.cos(a), 0, Math.sin(a)), along = new Vec3(-Math.sin(a), 0, Math.cos(a));
         Puffs.add(mid.add(out.scale(r)).add(0, 0.12, 0), out.scale(0.13 + 0.1 * k).add(along.scale(0.15 + 0.07 * k)).add(0, 0.012 + 0.02 * k, 0), 0.006F, 0.16F + 0.08F * k, 0.5F + 0.45F * k, 22, 0, wet ? 1 : 0.55F, (wet ? 0.34F : 0.3F) * k + 0.04F);
      }
      // rings of the suit's own light running out from under the feet, one behind the other
      if (t % 7 == 0) {
         Wake.glow(mid.x, top + 0.02, mid.z, 0.25F, 1.5F + 2.3F * near, 0.75F * k, 26, glow);
      }
      if (t % 28 == 0) {
         Wake.glow(mid.x, top + 0.03, mid.z, 0.4F, 3.6F + 3 * near, 0.5F * k, 40, glow);
      }
      if (wet) {
         // standing waves, and drops that climb the jets in two spirals before they let go
         if (t % 5 == 0) {
            Wake.ring(mid.x, top, mid.z, 0.5F, 2.2F + 3.4F * near, 0.75F * k, 34);
         }
         if (near > 0.45F) {
            for (int s = 0; s < 2; s++) {
               double a = -t * 0.34 + s * Math.PI, r = 0.75 + 0.15 * Math.sin(t * 0.2);
               mc.level.addParticle(ParticleTypes.SPLASH, mid.x + Math.cos(a) * r, top + 0.15, mid.z + Math.sin(a) * r, -Math.sin(a) * 0.22, 0.34 + 0.25 * k, Math.cos(a) * 0.22);
               Puffs.spark(mid.add(Math.cos(a) * r, 0.1, Math.sin(a) * r), new Vec3(-Math.sin(a) * 0.1, 0.13 + 0.1 * k, Math.cos(a) * 0.1), 0xBFE8FF);
            }
         }
      } else if (near > 0.3F) {
         BlockState ground = mc.level.getBlockState(hit.getBlockPos());
         var chip = new BlockParticleOption(ParticleTypes.BLOCK, ground);
         for (int i = 0; i < 1 + 2 * k; i++) {                 // chips of the ground thrown along the spin
            double a = dice.nextDouble() * Mth.TWO_PI, r = 0.7 + dice.nextDouble() * 0.9;
            mc.level.addParticle(chip, mid.x + Math.cos(a) * r, top + 0.1, mid.z + Math.sin(a) * r, Math.cos(a) * 1.4 - Math.sin(a) * 2.2, 1.2 + 1.6 * k, Math.sin(a) * 1.4 + Math.cos(a) * 2.2);
         }
         if (near > 0.6F && t % 3 == 0) {                      // and hot grit where the flame touches
            double a = dice.nextDouble() * Mth.TWO_PI;
            Puffs.spark(mid.add(Math.cos(a) * 0.35, 0.06, Math.sin(a) * 0.35), new Vec3(Math.cos(a) * 0.16, 0.1, Math.sin(a) * 0.16), glow);
         }
      }
   }

   private static int glow(Player p) {
      var own = dev.skyforge.ai.forge.Forge.of(SuitHelper.active(p));
      if (own != null && own.flame >= 0) {
         return own.flame;
      }
      Suit s = SuitHelper.active(p);
      return s == null || Jets.only(p) ? 0x8CD8FF : SuitRender.glowColor(s) & 0xFFFFFF;
   }

   // ---- caught in a fall ----

   private static void caught(Minecraft mc, Player p) {
      Suit suit = SuitHelper.active(p);
      PosePayload pose = ClientState.POSES.get(p.getId());
      boolean flying = pose != null && pose.flying(), able = suit != null && !flying && p.isAlive() && SuitHelper.powered(p) && SuitHelper.canFly(p) && !p.isInWater() && !p.getAbilities().flying && !p.isFallFlying();
      float[] c = CATCH.get(p.getId());
      double down = p.yo - p.getY();
      if (!able) {
         CATCH.remove(p.getId());
         return;
      }
      if (c == null) {
         if (p.onGround() || down < 0.75) {
            return;
         }
         BlockHitResult hit = below(p, 13);
         if (hit.getType() == HitResult.Type.MISS) {
            return;
         }
         CATCH.put(p.getId(), c = new float[]{46, 0, 0});
         Shots.ring(p.position(), new Vec3(0, 1, 0), VIOLET, 0.2F, 1.7F, 10);
      }
      BlockHitResult hit = below(p, 9);
      boolean ground = hit.getType() != HitResult.Type.MISS;
      if (p.onGround()) {
         if (c[1] == 0) {                                     // touchdown: the plasma runs flat over the floor and is gone
            c[1] = 1;
            c[0] = Math.min(c[0], 9);
            Vec3 at = p.position().add(0, 0.05, 0);
            Shots.ring(at, new Vec3(0, 1, 0), VIOLET, 0.3F, 2.6F, 12);
            Wake.glow(at.x, at.y, at.z, 0.4F, 4.4F, 0.9F, 26, VIOLET);
            for (int i = 0; i < 30; i++) {
               double a = i / 30.0 * Mth.TWO_PI;
               Puffs.fire(at.add(Math.cos(a) * 0.4, 0.08, Math.sin(a) * 0.4), new Vec3(Math.cos(a) * 0.27, 0.005, Math.sin(a) * 0.27), 0.012F, 0.16F, 0.12F, 11, PLASMA);
            }
         }
      } else if (ground && c[0] > 0) {
         float near = 1 - (float)Math.min(1, (p.getY() - hit.getLocation().y) / 9);
         Vec3 at = new Vec3(p.getX(), hit.getLocation().y + 0.08, p.getZ());
         for (int i = 0; i < 2 + 5 * near; i++) {             // low tongues licking outwards, never higher than the knee
            double a = mc.level.random.nextDouble() * Mth.TWO_PI, r = 0.15 + 0.25 * near;
            Puffs.fire(at.add(Math.cos(a) * r, 0, Math.sin(a) * r), new Vec3(Math.cos(a) * 0.2 * (0.5 + near), 0.01, Math.sin(a) * 0.2 * (0.5 + near)), 0.01F, 0.1F + 0.07F * near, 0.1F, 10, PLASMA);
         }
         if (p.tickCount % 4 == 0) {
            Wake.glow(at.x, at.y, at.z, 0.2F, 1 + 2 * near, 0.3F + 0.5F * near, 16, VIOLET);
         }
      }
      if (p.onGround() || down < 0.02) {
         c[0]--;                                              // they burn all the way down, and a moment longer
      }
      float burn = Math.min(1, c[0] / 8) * (p.onGround() ? 0.16F : 0.3F + 0.14F * (float)Mth.clamp(down, 0, 1));
      Fx.State fx = Fx.of(p);
      fx.throttle = Math.max(fx.throttle * 0.6F, burn);
      if (c[0] <= 0) {
         fx.throttle = 0;
         CATCH.remove(p.getId());
      }
   }
}
