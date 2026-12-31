package dev.skyforge.ai.motion;

import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;

/**
 * How a body flies on jets. Every tick the moves of the animation pack ({@link Clips}) are mixed by what the flyer is really doing,
 * and each joint chases the result on its own spring: hips first, then arms, legs last. Player Animator puts it on the model.
 */
public final class Flight {
   // right arm xyz, left arm xyz, right leg xyz, left leg xyz, head pitch, tilt, lean, sink, stretch
   static final int HEAD = 12, TILT = 13, LEAN = 14, SINK = 15, STRETCH = 16, SIZE = 17;
   private static final int LAUNCH = 16, IGNITE = 12, SHIFT = 9, HALT = 22;

   private final float[] now = new float[SIZE], old = new float[SIZE], speed = new float[SIZE];
   private float air, airOld, roll, rollOld, spin, spinOld, lastPace;
   private int launch, ignite, shift, gear, rollLeft, rollDir, crash, crashFor, turns, crashDir;
   /** Set while the arms may be posed: after Player Animator, not before. */
   public static boolean late;
   private int adrift, falling;
   private float fell, landed;
   private boolean hard;
   /** A move being looked at with /skyforge_moves, or null. */
   static String trial;
   private float power, settle, steer, yawWas = Float.NaN;
   private boolean flew, boosted, dropping;
   private int halt, calm, back, off;
   private boolean backing, going;
   private float open, openOld, beat, beatOld, sweep = 0.3F, sweepOld = 0.3F, reach;

   private static final int REVERSE = 15, LUNGE = 14;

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

   /** Falling without having flown, such as after letting go of a cable. */
   public void fall() {
      dropping = true;
   }

   public boolean crashing() {
      return crash > 0;
   }

   public void tick(Player p, PosePayload state, boolean braking, float landing) {
      System.arraycopy(now, 0, old, 0, SIZE);
      airOld = air;
      rollOld = roll;
      spinOld = spin;
      // only ever this suit's own flight: with the suit off, or another mod doing the flying, every number here runs back to nothing
      boolean ours = SuitHelper.active(p) != null, others = p.getAbilities().flying || p.isFallFlying() || p.isPassenger() || p.isSleeping();
      boolean flying = ours && state != null && state.flying(), boosting = flying && state.boosting();
      if (flying && crash == 0) {
         p.yBodyRot = Mth.rotLerp(boosting ? 0.6F : 0.3F, p.yBodyRot, p.getYHeadRot());
      }
      float yaw = p.yBodyRot * Mth.DEG_TO_RAD, t = p.tickCount;
      double dx = p.getX() - p.xo, dy = p.getY() - p.yo, dz = p.getZ() - p.zo;
      float ahead = (float)(dx * -Mth.sin(yaw) + dz * Mth.cos(yaw)), right = (float)(-dx * Mth.cos(yaw) - dz * Mth.sin(yaw));
      float pace = (float)Math.sqrt(dx * dx + dy * dy + dz * dz), surge = Mth.clamp(pace - lastPace, -0.5F, 0.5F);
      lastPace = pace;
      // measured from last tick, not from yRotO: the mouse moves that along with the view, so it never shows a turn
      float turn = Float.isNaN(yawWas) ? 0 : Mth.clamp(Mth.wrapDegrees(p.getYRot() - yawWas), -20, 20);
      yawWas = p.getYRot();
      if (flew && !flying) {
         dropping = true;                       // jets cut: a fall, until there is ground
      }
      adrift = dropping && dy > -0.04 ? adrift + 1 : 0;   // not coming down: something else is holding them up
      falling = dropping ? falling + 1 : 0;
      dropping &= ours && !others && adrift < 8 && falling < 300;
      dropping &= !flying && !p.onGround() && !p.isInWater() && !p.onClimbable() && p.isAlive();
      if (boosted && flying && !boosting && pace > 0.5F && crash == 0) {
         halt = HALT;
         speed[STRETCH] -= 0.05F;
         if (pace > 1) {
            var way = new net.minecraft.world.phys.Vec3(dx, dy, dz).normalize();
            Shots.ring(p.position().add(0, 0.9, 0).add(way.scale(1.4)), way, Motion.color(p), 0.3F, 2.6F, 9);
         }
      }
      halt = boosting || !flying ? 0 : Math.max(0, halt - 1);
      calm = flying && !boosting && halt == 0 && pace < 0.12F ? calm + 1 : 0;
      wings(flying, boosting, (float)dy);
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
         want = boosting ? boost(t, dx, dy, dz, turn, p.getXRot()) : hover(t, ahead, right, (float)dy, turn, surge);
         // changing direction is a move of its own
         boolean astern = !boosting && ahead < (backing ? -0.05F : -0.1F), onward = !boosting && ahead > (going ? 0.08F : 0.16F);
         back = astern && !backing ? REVERSE : astern ? Math.max(0, back - 1) : 0;
         off = onward && !going ? LUNGE : onward ? Math.max(0, off - 1) : 0;
         backing = astern;
         going = onward;
         if (back > 0 || off > 0) {
            float lean = want[LEAN];
            float[] move = back > 0 ? Clips.at("reverse", REVERSE - back) : Clips.at("lunge", LUNGE - off);
            move[LEAN] = lean;
            mix(want, move, (back + off) / 4F);
         }
         if (halt > 0) {
            float lean = want[LEAN] * 0.3F;
            float[] stop = Clips.at("stop", HALT - halt);
            stop[LEAN] = lean;
            mix(want, stop, halt > 6 ? 1 : halt / 6F);
         }
         if (braking) {
            float lean = want[LEAN] * 0.4F;
            want = Clips.at("brake", t);
            want[LEAN] = lean;
         }
         if (launch > 0) {
            mix(want, Clips.at("takeoff", LAUNCH - launch), launch / 4F);
         }
         limp(p, want, t);
      } else {
         want = new float[SIZE];
         back = off = 0;
         backing = going = false;
         if (dropping) {
            want = Clips.at("fall", t);
         }
         if (landing > 0.02F && ours) {
            if (landing > landed) {
               hard = fell > 0.62F;
               touch(p);
            }
            mix(want, Clips.at(hard ? "land" : "land_soft", (1 - landing) * 22), 1);
         }
      }
      landed = flying ? 0 : landing;
      fell = p.onGround() || landing > 0.02F ? 0 : Math.max(fell * 0.86F, (float)-dy);
      if (trial != null && p == net.minecraft.client.Minecraft.getInstance().player) {
         want = Clips.at(trial, t);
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
            want[i] += i % 3 == 0 ? speed[TILT] * (i < 6 ? 0.016F : 0.02F) : i % 3 == 2 && i >= 6 ? speed[LEAN] * -0.01F : 0;    // the hands stay by the hips
         }
         if (flying && i == STRETCH) {
            want[i] += Mth.clamp(surge * 0.5F, -0.12F, 0.14F);
         }
         speed[i] = (speed[i] + (want[i] - now[i]) * stiff) * keep;
         now[i] += speed[i];
      }
      now[STRETCH] = Mth.clamp(now[STRETCH], -0.22F, 0.24F);
      air += ((flying || dropping || landing > 0.02F && ours || crash > 0 || trial != null && p == net.minecraft.client.Minecraft.getInstance().player ? 1 : 0) - air) * 0.35F;
      if (air < 0.004F) {
         air = 0;
      }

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

   private void wings(boolean flying, boolean boosting, float dy) {
      openOld = open;
      beatOld = beat;
      sweepOld = sweep;
      open += ((flying || dropping ? 1 : 0) - open) * 0.2F;
      boolean effort = launch > 0 || dy > 0.12F || halt > 0;
      reach += ((dropping ? 0.05F : effort ? 0.62F : boosting ? 0.16F : 0.4F) - reach) * 0.2F;
      sweep += ((dropping ? 0.1F : halt > 0 ? -0.1F : boosting ? 0.95F : 0.32F) - sweep) * 0.18F;
      beat += effort ? 0.95F : boosting ? 0.6F : 0.42F;
   }

   /** Wings: how far each is swept back, how far raised, and how far the tip trails behind. */
   public float[] wings(float partial) {
      float o = Mth.lerp(partial, openOld, open), b = Mth.lerp(partial, beatOld, beat), s = Mth.lerp(partial, sweepOld, sweep);
      return new float[]{Mth.lerp(o, 1.38F, s + Mth.sin(b) * reach), Mth.lerp(o, -0.22F, 0.12F), Mth.lerp(o, 0.12F, Mth.sin(b - 0.9F) * reach * 0.6F)};
   }

   private static float ease(float k) {
      return k * k * k * (k * (6 * k - 15) + 10);
   }

   /** Lays a move over the limbs, head and lean, and leaves how far the body tilts and hangs alone. */
   private static void lay(float[] into, float[] move, float k) {
      move[TILT] = into[TILT];
      move[SINK] = into[SINK];
      mix(into, move, k);
   }

   /** Which way and how hard it is turning, -1 to 1: quick to start, slow to let go, so a flick of the view still reads as a turn. */
   private void steer(float turn, float full) {
      float to = Mth.clamp(turn / full, -1, 1);
      steer += (to - steer) * (Math.abs(to) > Math.abs(steer) || to * steer < 0 ? 0.34F : 0.13F);
   }

   /** Balancing, drifting and cruising: upright to a deep forward lean. */
   private float[] hover(float t, float ahead, float right, float dy, float turn, float surge) {
      float[] w = Clips.at("hover", t);
      // small corrections with the palms that come in bursts, as if finding balance
      float unsure = settle * settle, burst = Math.max(0, Mth.sin(t * 0.043F)) * Mth.sin(t * 0.55F) * 0.035F + unsure * Mth.sin(t * 0.62F) * 0.09F;
      w[0] += burst;
      w[3] -= burst;
      w[TILT] += unsure * Mth.sin(t * 0.41F) * 5 + Mth.clamp(surge * 70, -9, 12);     // leans into speeding up, rocks back from slowing down
      w[LEAN] += unsure * Mth.sin(t * 0.53F) * 7;
      // left alone for a while, the flyer finds something to do
      int act = calm / 150;
      if (act > 0) {
         mix(w, Clips.at(act % 3 == 1 ? "idle_hand" : act % 3 == 2 ? "idle_recline" : "idle_tip", t), Mth.sin(Mth.clamp((calm % 150) / 64F, 0, 1) * Mth.PI) * 1.5F);
      }
      mix(w, Clips.at("forward", t), ahead * 1.6F);
      mix(w, Clips.at("backward", t), -ahead * 2.6F);
      lay(w, Clips.at(right > 0 ? "strafe_right" : "strafe_left", t), Math.abs(right) * 1.8F);
      mix(w, Clips.at("up", t), dy * 2.2F);
      mix(w, Clips.at("down", t), -dy * 2.2F);
      steer(turn, 7);
      lay(w, Clips.at(steer > 0 ? "turn_right" : "turn_left", t), Math.abs(steer) * 1.15F);
      w[LEAN] += steer * Mth.clamp(ahead, 0, 1) * 14;       // the faster, the deeper
      return w;
   }

   /** Flat out: the body lies along the way it is going, tighter with every gear. */
   private float[] boost(float t, double dx, double dy, double dz, float turn, float look) {
      float along = Mth.clamp(90 - (float)Math.toDegrees(Math.atan2(dy, Math.max(0.01, Math.hypot(dx, dz)))), 0, 170);
      // hardly moving, the way it moves says nothing: point where the flyer looks
      along = Mth.lerp(Mth.clamp((float)Math.sqrt(dx * dx + dy * dy + dz * dz) * 1.6F, 0, 1), 90 + look, along);
      float[] w = Clips.at("boost", t);
      float tight = gear * 0.008F, buffet = Mth.sin(t * 1.9F) * 0.007F * gear;
      w[0] += buffet;
      w[3] -= buffet;
      w[2] -= tight;
      w[5] += tight;
      if (along > 138) {
         mix(w, Clips.at("dive", t), (along - 138) / 22);          // head first and thin as a needle
         w[TILT] = 90;
      }
      steer(turn, 6);
      mix(w, Clips.at(steer > 0 ? "bank_right" : "bank_left", t), Math.abs(steer) * 1.1F);
      w[TILT] += along - 90;
      w[STRETCH] = 0.02F + gear * 0.013F;
      if (ignite > 0) {
         float lean = w[LEAN];
         float[] fire = Clips.at("ignite", IGNITE - ignite);
         fire[TILT] *= along / 90;
         fire[LEAN] = lean;
         mix(w, fire, ignite / 3F);
      }
      if (shift > 0) {
         float k = Mth.sin(shift / (float)SHIFT * Mth.PI);
         w[2] += k * 0.14F;
         w[5] -= k * 0.14F;
         w[LEAN] += Mth.sin(shift * 1.4F) * 14 * k;
      }
      w[LEAN] = Mth.clamp(w[LEAN], -78, 78);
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

   float at(int i, float partial) {
      return Mth.lerp(partial, old[i], now[i]);
   }

   /** Dust off the ground, more of it the harder they came down. */
   private void touch(Player p) {
      var dice = p.level().random;
      var under = p.level().getBlockState(p.getOnPos());
      int n = hard ? 40 : 14;
      for (int i = 0; i < n; i++) {
         double a = i / (double)n * Math.PI * 2, out = (hard ? 0.34 : 0.14) * (0.7 + dice.nextDouble() * 0.6), x = p.getX() + Math.cos(a) * 0.5, z = p.getZ() + Math.sin(a) * 0.5;
         if (!under.isAir()) {
            p.level().addParticle(new net.minecraft.core.particles.BlockParticleOption(net.minecraft.core.particles.ParticleTypes.BLOCK, under), x, p.getY() + 0.1, z, Math.cos(a) * out * 8, 0.2, Math.sin(a) * out * 8);
         }
         if (i % 2 == 0) {
            Puffs.add(new net.minecraft.world.phys.Vec3(x, p.getY() + 0.15, z), new net.minecraft.world.phys.Vec3(Math.cos(a) * out, 0.02 + dice.nextDouble() * 0.03, Math.sin(a) * out), 0.01F, 0.22F, hard ? 0.85F : 0.45F, hard ? 26 : 16, 0, 0.75F, hard ? 0.4F : 0.25F);
         }
      }
      if (hard) {
         Shots.ring(p.position().add(0, 0.12, 0), new net.minecraft.world.phys.Vec3(0, 1, 0), 0xD8D0C4, 0.4F, 3.4F, 10);
         if (p == net.minecraft.client.Minecraft.getInstance().player) {
            dev.skyforge.ai.mixin.Shake.ai$shake(0.8F);
         }
      }
   }

   /** Nothing to do with this suit's flight right now. */
   public boolean still(float partial) {
      return weight(partial) == 0 && roll == 0 && rollOld == 0 && spin == 0 && spinOld == 0;
   }

   float weight(float partial) {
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
      return 1 + at(STRETCH, partial) * weight(partial) * 0.12F;   // a hint of give, never a rubber body
   }
}
