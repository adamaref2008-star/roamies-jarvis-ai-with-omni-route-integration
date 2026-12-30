package dev.skyforge.ai.motion;

import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;

/**
 * How a body flies on jets. Every tick a pose is mixed from what the flyer is really doing, and each joint chases it
 * on its own spring: hips first, then arms, legs last. Big moves (lift-off, boost, gears, crashes) are short scenes on top.
 */
public final class Flight {
   // right arm xyz, left arm xyz, right leg xyz, left leg xyz, head pitch, tilt, lean, sink, stretch
   private static final int HEAD = 12, TILT = 13, LEAN = 14, SINK = 15, STRETCH = 16, SIZE = 17;
   private static final int LAUNCH = 16, IGNITE = 12, SHIFT = 9;

   private final float[] now = new float[SIZE], old = new float[SIZE], speed = new float[SIZE];
   private float air, airOld, roll, rollOld, spin, spinOld, lastPace;
   private int launch, ignite, shift, gear, rollLeft, rollDir, crash, crashFor, turns, crashDir;
   private float power, settle;
   private boolean flew, boosted;

   private static float[] pose(float... v) {
      return java.util.Arrays.copyOf(v, SIZE);
   }

   private static void mix(float[] into, float[] other, float k) {
      k = Mth.clamp(k, 0, 1);
      k = k * k * (3 - 2 * k);
      for (int i = 0; i < SIZE; i++) {
         into[i] += (other[i] - into[i]) * k;
      }
   }

   /** Hit something. {@code power} 0 is a knock that throws the body back, 1 a full tumble. */
   public void crash(float power, int ticks, int dir) {
      this.power = power;
      crash = crashFor = ticks;
      crashDir = dir;
      turns = power < 0.15F ? 0 : power < 0.7F ? 1 : 2;
      launch = ignite = shift = 0;
      speed[STRETCH] -= 0.16F;
      for (int i = 0; i < 12; i++) {
         speed[i] += (float)Math.sin(i * 2.4) * (0.3F + power * 0.5F);
      }
   }

   public boolean crashing() {
      return crash > 0;
   }

   public void tick(Player p, PosePayload state, boolean braking, float landing) {
      System.arraycopy(now, 0, old, 0, SIZE);
      airOld = air;
      rollOld = roll;
      spinOld = spin;
      boolean flying = state != null && state.flying(), boosting = flying && state.boosting();
      if (flying && crash == 0) {
         p.yBodyRot = Mth.rotLerp(boosting ? 0.6F : 0.3F, p.yBodyRot, p.getYHeadRot());
      }
      float yaw = p.yBodyRot * Mth.DEG_TO_RAD, t = p.tickCount;
      double dx = p.getX() - p.xo, dy = p.getY() - p.yo, dz = p.getZ() - p.zo;
      float ahead = (float)(dx * -Mth.sin(yaw) + dz * Mth.cos(yaw)), right = (float)(-dx * Mth.cos(yaw) - dz * Mth.sin(yaw));
      float pace = (float)Math.sqrt(dx * dx + dy * dy + dz * dz), surge = Mth.clamp(pace - lastPace, -0.5F, 0.5F);
      lastPace = pace;
      float turn = Mth.clamp(Mth.wrapDegrees(p.getYRot() - p.yRotO), -20, 20);
      if (flying && !flew) {
         launch = LAUNCH;
         settle = 1;
      }
      if (boosting && !boosted) {
         ignite = IGNITE;
      }
      int g = boosting ? state.gear() : 0;
      if (g > gear && gear > 0) {
         shift = SHIFT;
         speed[STRETCH] += 0.09F;
      }
      gear = g;
      flew = flying;
      boosted = boosting;
      settle = Math.max(0, settle - 0.022F);
      launch = Math.max(0, launch - 1);
      ignite = Math.max(0, ignite - 1);
      shift = Math.max(0, shift - 1);

      float[] want;
      if (flying) {
         want = boosting ? boost(t, dx, dy, dz, turn) : hover(t, ahead, right, (float)dy, turn);
         if (braking) {
            // stand on the jets: hips forward, soles and palms at whatever is coming
            float shake = Mth.sin(t * 2.3F) * 0.05F;
            mix(want, pose(-1.35F + shake, 0.15F, 0.5F, -1.2F - shake, -0.15F, -0.5F, -1.05F, 0, 0.16F, -0.62F, 0, -0.16F, 0.5F, -40, want[LEAN] * 0.4F, 0, -0.05F), 1);
         }
         if (launch > 11) {
            mix(want, pose(0.85F, 0, 0.35F, 0.85F, 0, -0.35F, -0.95F, 0, 0.12F, 0.65F, 0, -0.08F, 0.25F, 20, 0, -0.34F, -0.15F), 1);
         } else if (launch > 0) {
            // straight up the middle, a little corkscrew as the jets find their balance
            float k = launch / 11F;
            mix(want, pose(0.05F, 0, 0.16F, 0.05F, 0, -0.16F, 0.06F, 0, 0, -0.05F, 0, 0, -0.75F, -4, Mth.sin(launch * 0.9F) * 13 * k, 0, 0.17F * k), k * 1.6F);
         }
         limp(p, want, t);
      } else {
         want = new float[SIZE];
         // down on one knee, a hand to the ground, then up
         mix(want, pose(-0.75F, 0, 0.1F, 0.95F, 0, -0.75F, -1.35F, 0, 0.12F, 0.95F, 0, -0.1F, 0.5F, 27, 0, -0.44F, landing > 0.8F ? -0.2F : 0), landing > 0.4F ? 1 : landing * 2.5F);
      }
      if (crash > 0) {
         tumble(want, t);
      } else {
         spin = spinOld = 0;
      }

      boolean loose = crash > 6;
      for (int i = 0; i < SIZE; i++) {
         float stiff = loose ? 0.34F : i < 6 ? 0.21F : i < 12 ? 0.14F : i == HEAD ? 0.28F : i == STRETCH ? 0.3F : 0.19F;
         float keep = i < 6 ? 0.64F : i < 12 ? 0.7F : i == HEAD ? 0.5F : i == STRETCH ? 0.66F : 0.6F;
         if (flying && i < 12 && crash == 0) {
            // limbs drag against whatever the hips just did
            want[i] += i % 3 == 0 ? speed[TILT] * (i < 6 ? 0.03F : 0.022F) : i % 3 == 2 ? speed[LEAN] * -0.01F : 0;
         }
         if (flying && i == STRETCH) {
            want[i] += Mth.clamp(surge * 0.5F, -0.12F, 0.14F);
         }
         speed[i] = (speed[i] + (want[i] - now[i]) * stiff) * keep;
         now[i] += speed[i];
      }
      now[STRETCH] = Mth.clamp(now[STRETCH], -0.22F, 0.24F);
      air += ((flying || landing > 0.02F ? 1 : 0) - air) * 0.35F;

      if (rollLeft == 0 && crash == 0 && state != null && (state.has(PosePayload.ROLL_LEFT) || state.has(PosePayload.ROLL_RIGHT))) {
         rollLeft = 15;
         rollDir = state.has(PosePayload.ROLL_RIGHT) ? 1 : -1;
         speed[LEAN] -= rollDir * 7;
      }
      if (rollLeft > 0 && --rollLeft > 0) {
         roll = rollDir * 360 * ease(1 - rollLeft / 15F);
      } else if (roll != 0) {
         roll = rollOld = 0;
         speed[LEAN] += rollDir * 8;
      }
   }

   private static float ease(float k) {
      return k * k * k * (k * (6 * k - 15) + 10);
   }

   /** Balancing, drifting and cruising: upright to a deep forward lean. */
   private float[] hover(float t, float ahead, float right, float dy, float turn) {
      float s = Mth.sin(t * 0.09F), c = Mth.cos(t * 0.067F);
      // small corrections with the palms that come in bursts, as if finding balance
      float burst = Math.max(0, Mth.sin(t * 0.043F)) * Mth.sin(t * 0.55F) * 0.09F, unsure = settle * settle;
      burst += unsure * Mth.sin(t * 0.62F) * 0.2F;
      float[] w = pose(0.12F + s * 0.05F + burst, 0, 0.66F + c * 0.05F + unsure * 0.2F, 0.12F - s * 0.05F - burst, 0, -0.66F - c * 0.05F - unsure * 0.2F,
         -0.15F + s * 0.05F + burst * 0.8F, 0, 0.1F, 0.09F - s * 0.05F - burst * 0.8F, 0, -0.09F, 0.05F, 3 + s * 2 + unsure * Mth.sin(t * 0.41F) * 7, c * 3 + unsure * Mth.sin(t * 0.53F) * 11, s * 0.05F);
      float kick = Mth.sin(t * 0.32F) * 0.07F;
      mix(w, pose(0.95F + burst, 0, 0.44F, 0.95F - burst, 0, -0.44F, 0.34F + kick, 0, 0.05F, 0.08F - kick, 0, -0.05F, -0.85F, 57, c * 2), ahead * 1.6F);
      mix(w, pose(-0.7F, 0, 0.42F, -0.7F, 0, -0.42F, -0.62F, 0, 0.1F, -0.3F, 0, -0.1F, 0.2F, -22), -ahead * 2.6F);
      // sideways: lean in, near arm tucked, far arm pushing
      float side = Mth.clamp(right * 1.8F, -1, 1), k = Math.abs(side);
      w[LEAN] += side * 34 + turn * 2.4F;
      w[2] += (side < 0 ? 0.65F : -0.3F) * k;
      w[5] += (side > 0 ? -0.65F : 0.3F) * k;
      w[8] += side * -0.22F;
      w[11] += side * -0.22F;
      // up: one clean line. down: arms out like a parachute, knees up
      mix(w, pose(0.02F, 0, 0.14F, 0.02F, 0, -0.14F, 0.1F, 0, 0.01F, 0, 0, -0.01F, -0.6F, 5, w[LEAN] * 0.6F, 0, 0.04F), dy * 2.2F);
      mix(w, pose(-0.35F, 0, 1.25F, -0.35F, 0, -1.25F, -0.7F, 0, 0.16F, -0.25F, 0, -0.16F, 0.45F, -8, w[LEAN]), -dy * 2.2F);
      return w;
   }

   /** Flat out: the body lies along the way it is going, tighter with every gear. */
   private float[] boost(float t, double dx, double dy, double dz, float turn) {
      float along = Mth.clamp(90 - (float)Math.toDegrees(Math.atan2(dy, Math.max(0.01, Math.hypot(dx, dz)))), 0, 170);
      float open = 0.4F - gear * 0.075F, buffet = Mth.sin(t * 1.9F) * 0.007F * gear, flutter = Mth.sin(t * 0.7F) * 0.04F;
      float[] w = pose(0.3F - gear * 0.05F + buffet, 0, open, 0.3F - gear * 0.05F - buffet, 0, -open,
         0.05F + flutter, 0, 0.02F, 0.05F - flutter, 0, -0.02F, -1.15F, along, turn * 7.5F, 0, 0.02F + gear * 0.013F);
      // bank hard, with the inside arm out as a rudder
      float bank = Mth.clamp(turn / 9, -1, 1);
      if (bank > 0) {
         w[2] += bank * 0.8F;
         w[0] -= bank * 0.25F;
      } else {
         w[5] += bank * 0.8F;
         w[3] += bank * 0.25F;
      }
      w[6] += bank * 0.16F;
      w[9] -= bank * 0.16F;
      if (ignite > 7) {
         // gather in: knees up, fists to the chest
         mix(w, pose(-1.05F, -0.55F, 0.1F, -1.05F, 0.55F, -0.1F, -1.2F, 0, 0.06F, -0.95F, 0, -0.06F, 0.4F, along * 0.4F, 0, 0, -0.15F), 1);
      } else if (ignite > 0) {
         // and throw everything back at once
         mix(w, pose(0.8F, 0, 0.75F, 0.8F, 0, -0.75F, 0.28F, 0, 0.12F, 0.28F, 0, -0.12F, -1.3F, along + 5, w[LEAN], 0, 0.15F), ignite / 7F * 1.5F);
      }
      if (shift > 0) {
         float k = Mth.sin(shift / (float)SHIFT * Mth.PI);
         w[2] += k * 0.55F;
         w[5] -= k * 0.55F;
         w[LEAN] += Mth.sin(shift * 1.4F) * 14 * k;
      }
      w[LEAN] = Mth.clamp(w[LEAN], -75, 75);
      return w;
   }

   /** Out of control: limbs loose, end over end, then arms and legs out to catch it. */
   private void tumble(float[] want, float t) {
      crash--;
      float k = 1 - crash / (float)crashFor;
      if (crash > 6) {
         float wild = 0.5F + power * 0.9F;
         float[] flail = new float[SIZE];
         for (int i = 0; i < 12; i++) {
            flail[i] = Mth.sin(t * (0.75F + i * 0.06F) + i * 2.1F) * wild * (i % 3 == 1 ? 0.35F : i < 6 ? 1.1F : 0.8F);
         }
         flail[0] -= 0.8F;
         flail[3] -= 0.8F;
         flail[2] += 0.7F;
         flail[5] -= 0.7F;
         flail[HEAD] = -0.5F;
         flail[TILT] = turns == 0 ? -48 : 25;
         flail[LEAN] = crashDir * (20 + power * 40) * Mth.cos(t * 0.3F);
         mix(want, flail, 1);
      } else {
         mix(want, pose(-0.5F, 0, 1.3F, -0.5F, 0, -1.3F, -0.75F, 0, 0.3F, 0.3F, 0, -0.3F, 0.2F, -10, crashDir * -9, 0, 0), crash / 4F);
      }
      // backwards, as the feet keep going
      float s = 1 - (1 - k) * (1 - k);
      spin = -360 * turns * s;
      if (crash == 0) {
         spin = spinOld = 0;
      }
   }

   /** Short of thrusters: flail, and hang towards the side with nothing under it. */
   private static void limp(Player p, float[] want, float t) {
      int n = SuitHelper.active(p) == Suit.RIG ? SuitHelper.thrusters(p) : 4;
      if (n < 4) {
         float panic = (4 - n) * 0.15F;
         for (int i = 0; i < 12; i++) {
            want[i] += Mth.sin(t * (0.4F + i * 0.05F) + i * 1.9F) * panic * (i % 3 == 1 ? 0.3F : 1);
         }
         want[LEAN] += SuitHelper.imbalance(p) * -16 + Mth.sin(t * 0.3F) * 5 * (4 - n);
         want[TILT] += Mth.sin(t * 0.23F) * 4 * (4 - n);
      }
   }

   private float at(int i, float partial) {
      return Mth.lerp(partial, old[i], now[i]);
   }

   private float weight(float partial) {
      return Mth.lerp(partial, airOld, air);
   }

   public float tilt(float partial) {
      return at(TILT, partial) * weight(partial) + Mth.lerp(partial, spinOld, spin);
   }

   public float lean(float partial) {
      return at(LEAN, partial) * weight(partial) + Mth.lerp(partial, rollOld, roll);
   }

   public float sink(float partial) {
      return at(SINK, partial) * weight(partial);
   }

   public float stretch(float partial) {
      return 1 + at(STRETCH, partial) * weight(partial);
   }

   public void apply(PlayerModel<?> m, float partial) {
      float w = weight(partial);
      if (w < 0.01F) {
         return;
      }
      ModelPart[] limbs = {m.rightArm, m.leftArm, m.rightLeg, m.leftLeg};
      for (int i = 0; i < 4; i++) {
         limbs[i].xRot = Mth.lerp(w, limbs[i].xRot, at(i * 3, partial));
         limbs[i].yRot = Mth.lerp(w, limbs[i].yRot, at(i * 3 + 1, partial));
         limbs[i].zRot = Mth.lerp(w, limbs[i].zRot, at(i * 3 + 2, partial));
      }
      m.head.xRot += at(HEAD, partial) * w;
   }
}
