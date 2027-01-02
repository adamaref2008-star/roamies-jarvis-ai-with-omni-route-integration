package dev.skyforge.ai.motion;

import dev.skyforge.ai.view.Look;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;

/**
 * How a body flies on this suit's jets, and nothing else: with the feet on the ground or another mod doing the flying every number here is nought.
 * Each move ({@link Clips}) has a share in the pose that swells and fades with what the flyer is really doing, so there is
 * never a switch from one to the next. Every joint then follows on a spring that cannot overshoot, hips first and feet last, and between two
 * ticks it is drawn along a curve that keeps its speed, so it is as smooth as the screen is fast.
 */
public final class Flight {
   // right arm xyz, left arm xyz, right leg xyz, left leg xyz, head pitch, tilt, lean, sink
   static final int HEAD = 12, TILT = 13, LEAN = 14, SINK = 15, SIZE = 16;
   private static final int LIFTOFF = 22, SURGE = 18, FLARE = 28, ROLL = 18;
   private static final String[] LOOPS = {"glide", "back", "side_right", "side_left", "rise", "descend", "turn_right", "turn_left", "airbrake", "idle_recline", "idle_drift"};

   /** Set while the arms may be posed: once the game and every other mod are done with the body, not before. */
   public static boolean late;
   /** A move being looked at with /skyforge_moves, or null. */
   static String trial;
   /** The same from the menu: which move, how far into it, and in whose style. */
   private static String shown;
   private static int shownAt;
   private static FlightStyle.Fly shownStyle = FlightStyle.Fly.CLASSIC;

   private final Spring[] joint = new Spring[SIZE];
   private final Spring air = new Spring(), fast = new Spring(), bank = new Spring(), needle = new Spring();
   private final Spring rightUp = new Spring(), leftUp = new Spring();
   private final Spring[] free = {new Spring(), new Spring()};
   private final float[] share = new float[LOOPS.length];
   private float spin, spinOld, lastPace, push, power, yawWas = Float.NaN, facing = Float.NaN, along, across, fell, near, twirl, twirlOld;
   private int liftoff = LIFTOFF, surge = SURGE, flare = FLARE, rolling, rollDir = 1, calm;
   private int crash, crashFor, turns, crashDir, adrift, falling;
   private boolean flew, boosted, dropping, hard;
   private FlightStyle.Fly style = FlightStyle.Fly.CLASSIC;
   private FlightStyle.Land landing;
   private int landed, aloft;
   private double floor;
   private float open, openOld, beat, beatOld, sweep = 0.3F, sweepOld = 0.3F, reach;

   public Flight() {
      for (int i = 0; i < SIZE; i++) {
         joint[i] = new Spring();
      }
   }

   /** Goes to where it is told as fast as it can without ever swinging past. */
   private static final class Spring {
      float now, old, speed, speedOld;

      void to(float want, float quick) {
         old = now;
         speedOld = speed;
         float off = now - want, e = (float)Math.exp(-quick), k = speed + quick * off;
         now = want + (off + k) * e;
         speed = (speed - quick * k) * e;
         if (Math.abs(now - want) < 1.0E-4F && Math.abs(speed) < 1.0E-4F) {
            now = want;
            speed = 0;
         }
      }

      /** Between two ticks: a curve that leaves with the old speed and arrives with the new one. */
      float at(float k) {
         float r = 1 - k;
         return old * (1 + 2 * k) * r * r + speedOld * k * r * r + now * k * k * (3 - 2 * k) + speed * k * k * (k - 1);
      }
   }

   private static float smooth(float k) {
      k = Mth.clamp(k, 0, 1);
      return k * k * (3 - 2 * k);
   }

   private static void mix(float[] into, float[] other, float k) {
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
      liftoff = LIFTOFF;
      surge = SURGE;
      flare = FLARE;
      for (int i = 0; i < 12; i++) {
         joint[i].speed += (float)Math.sin(i * 2.4) * (0.3F + power * 0.5F);
      }
   }

   /** Falling without having flown, such as after letting go of a cable. */
   public void fall() {
      dropping = true;
   }

   /** Shows a move on your own body for as long as this keeps being called; null stops. */
   public static void show(String move, int at, int style) {
      shown = move;
      shownAt = at;
      shownStyle = FlightStyle.Fly.values()[style];
   }

   /** Whatever it was in the middle of, it forgets: the next tick starts from a body standing still. */
   public void forget() {
      for (Spring s : joint) {
         s.now = s.old = s.speed = s.speedOld = 0;
      }
      air.now = air.old = air.speed = air.speedOld = 0;
      spin = spinOld = twirl = twirlOld = 0;
      crash = rolling = adrift = falling = aloft = 0;
      liftoff = LIFTOFF;
      surge = SURGE;
      flare = FLARE;
      flew = boosted = dropping = false;
      landing = null;
   }

   /** Anything of this suit's on the body at all: then other animation mods let go of it. */
   public boolean busy() {
      return air.now > 0.01F || air.old > 0.01F || crash > 0;
   }

   public boolean crashing() {
      return crash > 0;
   }

   public void tick(Player p, PosePayload state, boolean braking, float touched) {
      boolean me = p == Minecraft.getInstance().player, shown = (trial != null || Flight.shown != null) && me;
      twirlOld = twirl;
      style = me && Flight.shown != null ? shownStyle : FlightStyle.fly(p);
      spinOld = spin;
      // only ever this suit's own flight
      boolean ours = SuitHelper.active(p) != null, others = p.getAbilities().flying || p.isFallFlying() || p.isPassenger() || p.isSleeping();
      boolean flying = ours && !p.isPassenger() && !p.isSleeping() && state != null && state.flying(), boosting = flying && state.boosting();
      if (flying && crash == 0) {
         // from where we left it: the game turns the body round to walk backwards and sideways, every tick
         facing = Float.isNaN(facing) ? p.yBodyRotO : Mth.rotLerp(boosting ? 0.6F : 0.35F, facing, p.getYHeadRot());
         p.yBodyRot = facing;
      } else {
         facing = Float.NaN;
      }
      float yaw = p.yBodyRot * Mth.DEG_TO_RAD, t = p.tickCount;
      double dx = p.getX() - p.xo, dy = p.getY() - p.yo, dz = p.getZ() - p.zo;
      float ahead = (float)(dx * -Mth.sin(yaw) + dz * Mth.cos(yaw)), right = (float)(-dx * Mth.cos(yaw) - dz * Mth.sin(yaw));
      float pace = (float)Math.sqrt(dx * dx + dy * dy + dz * dz);
      push += (Mth.clamp(pace - lastPace, -0.2F, 0.2F) - push) * 0.3F;
      lastPace = pace;
      // measured from last tick, not from yRotO: the mouse moves that along with the view, so it never shows a turn
      float turn = Float.isNaN(yawWas) ? 0 : Mth.clamp(Mth.wrapDegrees(p.getYRot() - yawWas), -20, 20);
      yawWas = p.getYRot();
      boolean falls = dropping || flew;
      dropping |= flew && !flying;               // jets cut: a fall, until there is ground
      adrift = dropping && dy > -0.04 ? adrift + 1 : 0;   // not coming down: something else is holding them up
      falling = dropping ? falling + 1 : 0;
      dropping &= ours && !others && adrift < 8 && falling < 300;
      dropping &= !flying && !p.onGround() && !p.isInWater() && !p.onClimbable() && p.isAlive();

      liftoff = flying && !flew ? 0 : Math.min(LIFTOFF, liftoff + 1);
      surge = boosting && !boosted ? 0 : Math.min(SURGE, surge + 1);
      if (boosted && flying && !boosting && pace > 0.5F && crash == 0) {
         flare = 0;
         if (pace > 1) {
            var way = new net.minecraft.world.phys.Vec3(dx, dy, dz).normalize();
            Shots.ring(p.position().add(0, 0.9, 0).add(way.scale(1.4)), way, Motion.color(p), 0.3F, 2.6F, 9);
         }
      } else {
         flare = boosting || !flying ? FLARE : Math.min(FLARE, flare + 1);
      }
      calm = flying && !boosting && flare == FLARE && pace < 0.12F && Math.abs(turn) < 2 ? calm + 1 : 0;
      flew = flying;
      boosted = boosting;
      wings(flying, boosting, (float)dy);
      fast.to(boosting ? 1 : 0, 0.42F);
      bank.to(flying ? Mth.clamp(turn / 7, -1, 1) : 0, Math.abs(turn) > 1 ? 0.4F : 0.24F);

      float[] want;
      boolean landingNow = false;
      if (flying) {
         along += (ahead - along) * 0.24F;      // from forwards to backwards through the middle, not in one jump
         across += (right - across) * 0.3F;
         want = drift(t, along, across, (float)dy, braking);
         mix(want, race(t, dx, dy, dz, p.getXRot()), smooth(fast.now));
         want[TILT] += Mth.clamp(push * 60, -7, 7) * (1 - fast.now);     // leans into speeding up, sits back from slowing down
         float line = want[LEAN];
         approach(p, want, t, (float)dy, 1 - fast.now);
         play(want, "liftoff", liftoff, LIFTOFF, 1);
         play(want, "surge", surge, SURGE, 0.85F);
         play(want, "flare", flare, FLARE, 1);
         want[LEAN] = line;                      // whichever way it was leaning, it goes on leaning
         limp(p, want, t);
         landing = null;
      } else {
         along = across = 0;
         want = new float[SIZE];
         if (dropping) {
            want = Clips.at("freefall", t);
            approach(p, want, t, (float)dy, 1);
         }
         if (falls && aloft > 4 && ours && !others && p.onGround() && p.isAlive() && crash == 0) {
            hard = fell > 0.35F;                 // down, whether on the jets or long after they were cut
            landing = FlightStyle.land(p);
            landing = landing != FlightStyle.Land.AUTO ? landing : hard ? FlightStyle.Land.POINT : FlightStyle.Land.STEP;
            landed = 0;
            floor = p.getY();
            if (touched < 0.9F) {
               Motion.sound(p, dev.skyforge.registry.ModContent.LAND.get(), 1, 1);
            }
         }
         if (landing != null) {
            // setting off again gives the body back at once: walking and jumping are the game's own. Sliding on from the flight is not setting off.
            boolean off = p instanceof net.minecraft.client.player.LocalPlayer l ? l.input.forwardImpulse != 0 || l.input.leftImpulse != 0 || l.input.jumping : landed > 6 && dx * dx + dz * dz > 0.008;
            if (!ours || others || landed >= landing.ticks || Math.abs(p.getY() - floor) > 0.45 || off && landed > 2 || p.swinging || p.isUsingItem() || p.isCrouching() || p.isInWater()) {
               landing = null;
            } else {
               want = Clips.at(landing.clip, landed);
               want[SINK] -= (float)Math.max(0, p.getY() - floor);     // slamming down kicks the wearer up a hand's width; the suit stays on the floor
               landingNow = true;
               if (landed == (landing == FlightStyle.Land.STOMP ? 9 : landing == FlightStyle.Land.FLIP ? 17 : landing == FlightStyle.Land.FEATHER ? 13 : 1)) {
                  hard |= landing == FlightStyle.Land.STOMP;
                  touch(p);
               } else if (landing == FlightStyle.Land.SLIDE && landed < 16 && landed % 2 == 0) {
                  Puffs.add(p.position().add(-Mth.sin(yaw) * 0.5, 0.12, Mth.cos(yaw) * 0.5), new net.minecraft.world.phys.Vec3(-Mth.sin(yaw) * 0.08, 0.03, Mth.cos(yaw) * 0.08), 0.01F, 0.2F, 0.5F, 16, 0, 0.75F, 0.3F);
               }
            }
         }
      }
      aloft = flying || dropping ? p.onGround() ? 0 : aloft + 1 : 0;
      fell = p.onGround() ? 0 : Math.max(fell * 0.86F, (float)-dy);
      if (shown) {
         want = trial != null ? Clips.again(trial, p.tickCount) : Clips.at(style, Flight.shown, shownAt);
      }
      if (crash > 0) {
         tumble(want, t);
      } else {
         int over = landingNow && landing == FlightStyle.Land.FLIP ? landed : me && "land_flip".equals(Flight.shown) ? shownAt : -1;
         spin = over < 0 || over > 16 ? 0 : -360 * smooth((over - 1) / 15F);
         if (over == 17 || over < 0) {
            spinOld = 0;                         // all the way round is where it began
         }
      }
      if (landingNow) {
         landed++;
      }
      // round and round at top speed, and always on to upright before it stops
      boolean whirl = style == FlightStyle.Fly.SPIRAL && (boosting && crash == 0 && Math.abs(bank.now) < 0.5F || me && "cruise".equals(Flight.shown));
      if (whirl || twirl != 0) {
         twirl += 11;
         if (twirl >= 360) {
            twirl = whirl ? twirl - 360 : 0;
            twirlOld = whirl ? twirlOld - 360 : 0;
         }
      }

      if (flying && crash == 0) {                // the feet are the last to hear about it
         float back = Mth.clamp(joint[TILT].speed * -0.012F, -0.16F, 0.16F), wide = Mth.clamp(joint[LEAN].speed * -0.008F, -0.1F, 0.1F);
         want[6] += back;
         want[9] += back;
         want[8] += wide;
         want[11] += wide;
      }
      if (crash == 0 && (flying || dropping || me && Flight.shown != null && !Flight.shown.equals("stand"))) {        // what the wearer changed in the suit menu
         float legs = Look.of(Look.LEGS) * Mth.DEG_TO_RAD, arms = Look.of(Look.ARMS) * Mth.DEG_TO_RAD;
         want[2] += arms;
         want[5] -= arms;
         want[8] += legs;
         want[11] -= legs;
         want[6] += Look.of(Look.RIGHT_SWING) * Mth.DEG_TO_RAD;
         want[9] += Look.of(Look.LEFT_SWING) * Mth.DEG_TO_RAD;
         want[TILT] *= Look.of(Look.TILT);
         want[LEAN] *= Look.of(Look.BANK);
      }
      boolean aloft = crash == 0 && (flying || dropping || me && Flight.shown != null && !Flight.shown.equals("stand"));
      rightUp.to(aloft ? Look.of(Look.RIGHT_UP) : 0, 0.5F);
      leftUp.to(aloft ? Look.of(Look.LEFT_UP) : 0, 0.5F);
      float quick = Look.of(Look.SOFT);
      boolean loose = crash > 6;
      for (int i = 0; i < SIZE; i++) {
         joint[i].to(want[i], loose ? 0.8F : quick * (i < 6 ? 0.55F : i < 12 ? 0.44F : i == HEAD ? 0.6F : i == SINK ? 0.6F : 0.5F));
      }
      boolean on = Look.moves() && (flying || dropping || landingNow || crash > 0 || shown);
      if (!Look.moves()) {
         rolling = 0;
         spin = spinOld = twirl = twirlOld = 0;
      }
      air.to(on ? 1 : 0, on ? 0.6F : 0.9F);
      if (!on && air.now < 0.004F) {
         air.now = air.speed = 0;
      }
      // an arm with something else to do is given back to the game: a blow, a bow, a bite of bread
      boolean main = p.swinging && p.swingingArm == net.minecraft.world.InteractionHand.MAIN_HAND || p.isUsingItem();
      boolean off = p.swinging && p.swingingArm == net.minecraft.world.InteractionHand.OFF_HAND || p.isUsingItem();
      boolean lefty = p.getMainArm() == net.minecraft.world.entity.HumanoidArm.LEFT;
      free[0].to((lefty ? off : main) ? 1 : 0, 0.9F);
      free[1].to((lefty ? main : off) ? 1 : 0, 0.9F);

      if (rolling > 0) {
         rolling = rolling == ROLL ? 0 : rolling + 1;
      } else if (flying && crash == 0 && (state.has(PosePayload.ROLL_LEFT) || state.has(PosePayload.ROLL_RIGHT))) {
         rolling = 1;
         rollDir = state.has(PosePayload.ROLL_RIGHT) ? 1 : -1;
      }
   }

   /** Coming down onto something: the nearer it is, the more the feet reach for it. */
   private void approach(Player p, float[] want, float t, float dy, float most) {
      float to = 0;
      if (dy < -0.06F && most > 0.05F) {
         var from = p.position();
         var hit = p.level().clip(new net.minecraft.world.level.ClipContext(from, from.add(0, -4.5, 0), net.minecraft.world.level.ClipContext.Block.COLLIDER, net.minecraft.world.level.ClipContext.Fluid.NONE, p));
         if (hit.getType() != net.minecraft.world.phys.HitResult.Type.MISS) {
            to = 1 - (float)(from.y - hit.getLocation().y) / 4.5F;
         }
      }
      near += (to - near) * 0.4F;
      if (near > 0.01F) {
         float line = want[LEAN];
         mix(want, Clips.at("approach", t), smooth(near * 1.5F) * most);
         want[LEAN] = line;
      }
   }

   /** A move that is gone through once: it swells in, and lets go over its last third. */
   private static void play(float[] into, String name, int at, int all, float most) {
      if (at < all) {
         mix(into, Clips.at(name, at), most * smooth(at / 3F + 0.35F) * smooth((all - at) / (all * 0.4F)));
      }
   }

   /** Below top speed: every direction pulls its own share, and what is left over just hovers. */
   private float[] drift(float t, float ahead, float right, float dy, boolean braking) {
      int act = calm / 180;
      float idle = act == 0 ? 0 : smooth(Mth.sin(Mth.clamp((calm % 180) / 110F, 0, 1) * Mth.PI) * 1.4F), hold = braking ? 0.3F : 1;
      float[] aim = {ahead * 2 * hold, -ahead * 2.4F * hold, right * 2, -right * 2, dy * 1.9F, -dy * 1.9F, bank.now * 0.8F, -bank.now * 0.8F, braking ? 1.6F : 0, act % 2 == 1 ? idle : 0, act % 2 == 0 ? idle : 0};
      float sum = 0;
      for (int i = 0; i < aim.length; i++) {
         share[i] += (Mth.clamp(aim[i], 0, 1.6F) - share[i]) * 0.3F;
         sum += share[i];
      }
      float[] out = Clips.at(style, "hover", t);
      float rest = Math.max(0, 1 - sum), all = rest + sum;
      for (int k = 0; k < SIZE; k++) {
         out[k] *= rest / all;
      }
      for (int i = 0; i < share.length; i++) {
         if (share[i] > 0.004F) {
            float[] one = Clips.at(style, LOOPS[i], t);
            for (int k = 0; k < SIZE; k++) {
               out[k] += one[k] * share[i] / all;
            }
         }
      }
      out[LEAN] += bank.now * Mth.clamp(ahead * 1.6F, 0, 1) * 16;       // the faster, the deeper
      return out;
   }

   /** Flat out: the body lies along the way it is going. */
   private float[] race(float t, double dx, double dy, double dz, float look) {
      float along = Mth.clamp(90 - (float)Math.toDegrees(Math.atan2(dy, Math.max(0.01, Math.hypot(dx, dz)))), 0, 172);
      // hardly moving, the way it moves says nothing: point where the flyer looks
      along = Mth.lerp(smooth((float)Math.sqrt(dx * dx + dy * dy + dz * dz) * 1.4F), Mth.clamp(90 + look, 0, 172), along);
      float[] w = Clips.at(style, "cruise", t);
      needle.to(smooth((along - 122) / 40), 0.4F);
      mix(w, Clips.at(style, "needle", t), Mth.clamp(needle.now, 0, 1));
      mix(w, Clips.at(style, bank.now > 0 ? "bank_right" : "bank_left", t), Math.min(1, Math.abs(bank.now)));
      w[TILT] += along - 90;
      return w;
   }

   private void wings(boolean flying, boolean boosting, float dy) {
      openOld = open;
      beatOld = beat;
      sweepOld = sweep;
      open += ((flying || dropping ? 1 : 0) - open) * 0.2F;
      boolean effort = liftoff < LIFTOFF || dy > 0.12F || flare < FLARE;
      reach += ((dropping ? 0.05F : effort ? 0.62F : boosting ? 0.16F : 0.4F) - reach) * 0.2F;
      sweep += ((dropping ? 0.1F : flare < FLARE ? -0.1F : boosting ? 0.95F : 0.32F) - sweep) * 0.18F;
      beat += effort ? 0.95F : boosting ? 0.6F : 0.42F;
   }

   /** Wings: how far each is swept back, how far raised, and how far the tip trails behind. */
   public float[] wings(float partial) {
      float o = Mth.lerp(partial, openOld, open), b = Mth.lerp(partial, beatOld, beat), s = Mth.lerp(partial, sweepOld, sweep);
      return new float[]{Mth.lerp(o, 1.38F, s + Mth.sin(b) * reach), Mth.lerp(o, -0.22F, 0.12F), Mth.lerp(o, 0.12F, Mth.sin(b - 0.9F) * reach * 0.6F)};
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
         mix(want, new float[]{-0.5F, 0, 1.3F, -0.5F, 0, -1.3F, -0.75F, 0, 0.3F, 0.3F, 0, -0.3F, 0.2F, -10, crashDir * -9, 0}, smooth(crash / 4F));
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

   /** Puts the flight on the body. In the air nothing of the game's walk is left in it, whoever put it there. */
   public void put(net.minecraft.client.model.PlayerModel<?> m, float partial) {
      float w = weight(partial);
      if (w < 0.004F) {
         return;
      }
      w = w > 0.985F ? 1 : w;
      var limbs = new net.minecraft.client.model.geom.ModelPart[]{m.rightArm, m.leftArm, m.rightLeg, m.leftLeg};
      for (int k = 0; k < 4; k++) {
         var l = limbs[k];
         float mine = k < 2 ? w * (1 - free(k, partial)) : w, side = k % 2 == 0 ? -1 : 1;
         l.xRot = Mth.lerp(mine, l.xRot, at(k * 3, partial));
         l.yRot = Mth.lerp(mine, l.yRot, at(k * 3 + 1, partial));
         l.zRot = Mth.lerp(mine, l.zRot, at(k * 3 + 2, partial));
         // the joints too: crouching, swimming and other mods' walks move them
         l.x = Mth.lerp(mine, l.x, side * (k < 2 ? 5 : 1.9F));
         l.y = Mth.lerp(mine, l.y, k < 2 ? 2 : 12 - (k == 2 ? rightUp : leftUp).at(partial));
         l.z = Mth.lerp(mine, l.z, 0);
      }
      m.body.xRot *= 1 - w;
      m.body.yRot *= 1 - w * (1 - Math.max(free(0, partial), free(1, partial)));
      m.body.zRot *= 1 - w;
      m.body.y *= 1 - w;
      m.head.y *= 1 - w;
      m.head.xRot += at(HEAD, partial) * w;
   }

   private final float[] kept = new float[36];
   private boolean keeps, arms;

   private static net.minecraft.client.model.geom.ModelPart[] parts(net.minecraft.client.model.PlayerModel<?> m) {
      return new net.minecraft.client.model.geom.ModelPart[]{m.head, m.body, m.rightArm, m.leftArm, m.rightLeg, m.leftLeg};
   }

   /** Remembers the finished pose, so that {@link #hold} can put it back if anything moves the body between here and the drawing. */
   public void keep(net.minecraft.client.model.PlayerModel<?> m, float partial) {
      keep(m, partial, false);
   }

   /** {@code armed}: a weapon is in use, so the arms and the turn of the chest are kept as well, whoever else wants them. */
   public void keep(net.minecraft.client.model.PlayerModel<?> m, float partial, boolean armed) {
      boolean flying = weight(partial) > 0.01F;
      arms = armed && !flying;
      keeps = flying || armed;
      if (keeps) {
         int i = 0;
         for (var p : parts(m)) {
            kept[i++] = p.xRot;
            kept[i++] = p.yRot;
            kept[i++] = p.zRot;
            kept[i++] = p.x;
            kept[i++] = p.y;
            kept[i++] = p.z;
         }
      }
   }

   public void hold(net.minecraft.client.model.PlayerModel<?> m) {
      if (keeps) {
         int i = 0;
         for (var p : parts(m)) {
            if (arms && p != m.body && p != m.rightArm && p != m.leftArm) {
               i += 6;                          // legs and head stay as the walk has them
               continue;
            }
            p.xRot = kept[i++];
            p.yRot = kept[i++];
            p.zRot = kept[i++];
            p.x = kept[i++];
            p.y = kept[i++];
            p.z = kept[i++];
         }
         m.hat.copyFrom(m.head);
         m.jacket.copyFrom(m.body);
         m.rightSleeve.copyFrom(m.rightArm);
         m.leftSleeve.copyFrom(m.leftArm);
         m.rightPants.copyFrom(m.rightLeg);
         m.leftPants.copyFrom(m.leftLeg);
      }
   }

   float at(int i, float partial) {
      return joint[i].at(partial);
   }

   /** How far this arm is out on its own business. */
   float free(int arm, float partial) {
      return Mth.clamp(free[arm].at(partial), 0, 1);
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
      return weight(partial) == 0 && rolling == 0 && spin == 0 && spinOld == 0 && twirl == 0;
   }

   float weight(float partial) {
      return Mth.clamp(air.at(partial), 0, 1);
   }

   public float tilt(float partial) {
      return at(TILT, partial) * weight(partial) + Mth.lerp(partial, spinOld, spin);
   }

   public float lean(float partial) {
      float k = rolling == 0 ? 0 : (rolling - 1 + partial) / ROLL;
      return at(LEAN, partial) * weight(partial) + rollDir * 360 * k * k * k * (k * (6 * k - 15) + 10) + Mth.lerp(partial, twirlOld, twirl);
   }

   public float sink(float partial) {
      return at(SINK, partial) * weight(partial);
   }

   /** A suit is metal: it doesn't. */
   public float stretch(float partial) {
      return 1;
   }
}
