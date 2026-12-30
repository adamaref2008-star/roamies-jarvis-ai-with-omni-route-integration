package dev.skyforge.ai;

import dev.skyforge.client.FlightController;
import dev.skyforge.net.Action;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.Input;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.levelgen.Heightmap;
import net.neoforged.neoforge.client.event.MovementInputUpdateEvent;

/** Flies the suit by holding the same controls a player would. Any movement key takes it back. */
final class Autopilot {
   private enum Mode { OFF, CLIMB, GO, LAND }

   private static final int TAP_GAP = 12;          // two jumps closer than this would switch the thrusters off
   private static final double COAST = 6;         // ticks' worth of drift after the controls are let go
   private static Mode mode = Mode.OFF;
   private static double x, z, height;
   private static boolean landAfter, sprinting, rising;
   private static String place = "";
   private static int sinceJump, waiting, stuck, braking;
   private static double best;

   private Autopilot() {
   }

   static String status() {
      if (Trip.on()) {
         return Trip.doing();
      }
      if (NanoPilot.on()) {
         return "fighting by itself, " + NanoPilot.doing();
      }
      return switch (mode) {
         case OFF -> "off";
         case CLIMB -> "changing height to y " + (int)height;
         case GO -> "flying to " + place;
         case LAND -> "landing";
      };
   }

   static String go(LocalPlayer p, double tx, double tz, String name, boolean land) {
      String no = ready(p);
      if (no != null) {
         return no;
      }
      x = tx;
      z = tz;
      place = name;
      landAfter = land;
      begin(Mode.GO);
      return "Flying to " + name + ", " + (int)Math.hypot(tx - p.getX(), tz - p.getZ()) + " blocks away. Any movement key takes back control.";
   }

   static String climb(LocalPlayer p, double by) {
      String no = ready(p);
      if (no != null) {
         return no;
      }
      height = p.getY() + by;
      begin(Mode.CLIMB);
      return by >= 0 ? "Going up " + (int)by + "." : "Going down " + (int)-by + ".";
   }

   static String land(LocalPlayer p) {
      if (!FlightController.flying(p)) {
         return "Already on foot.";
      }
      begin(Mode.LAND);
      return "Landing.";
   }

   static boolean stop() {
      boolean other = Trip.stop() | NanoPilot.stop();
      return halt() || other;
   }

   private static boolean halt() {
      boolean was = mode != Mode.OFF;
      mode = Mode.OFF;
      sprint(false);
      if (was) {
         outOfGear();                              // or the suit would fly on by itself
      }
      return was;
   }

   /** For the other pilots: no gear of its own, and a height to keep. */
   static void coast() {
      outOfGear();
      braking = 0;
      sinceJump++;
   }

   static void hold(Input in, double off) {
      lift(in, off);
   }

   private static void outOfGear() {
      try {
         dev.skyforge.ai.mixin.FlightGear.ai$gear(0);
      } catch (Throwable e) {
         braking = 2;                              // the player's own way down: a tap back for each gear
      }
   }

   private static void begin(Mode m) {
      sprint(false);
      mode = m;
      waiting = stuck = 0;
      sinceJump = TAP_GAP;
      rising = false;
      best = Double.MAX_VALUE;
   }

   private static String ready(LocalPlayer p) {
      Trip.stop();
      NanoPilot.stop();
      if (!SuitHelper.canFly(p)) {
         return "The suit can't fly right now: it needs a powered suit with thrusters.";
      }
      if (!FlightController.flying(p)) {
         FlightController.send(Action.TOGGLE_FLIGHT);
      }
      return null;
   }

   private static void finish(String kind, String said) {
      halt();
      Link.show(said);
      Link.send(kind, said);
   }

   static void sprint(boolean on) {
      if (on != sprinting) {
         sprinting = on;
         Minecraft.getInstance().options.keySprint.setDown(on);
      }
   }

   static void steer(MovementInputUpdateEvent e) {
      if (!(e.getEntity() instanceof LocalPlayer p)) {
         return;
      }
      Input in = e.getInput();
      if (Trip.on() || NanoPilot.on()) {
         if (Minecraft.getInstance().screen == null || Trip.on()) {
            if (Trip.on()) {
               Trip.steer(p, in);
            } else {
               NanoPilot.steer(p, in);
            }
         }
         return;
      }
      if (mode == Mode.OFF) {
         if (braking > 0 && FlightController.flying(p) && in.forwardImpulse == 0) {
            if (FlightController.gear() == 0 && braking == 2) {
               braking = 0;
            } else {
               braking = braking == 2 ? 1 : 2;     // press, let go, press
               in.forwardImpulse = braking == 1 ? -1 : 0;
            }
         }
         return;
      }
      braking = 0;
      if (in.forwardImpulse != 0 || in.leftImpulse != 0 || in.jumping || in.shiftKeyDown) {
         finish("auto", "The pilot took back control.");
         return;
      }
      if (!FlightController.flying(p)) {
         if (mode == Mode.LAND && p.onGround()) {
            finish("arrived", "Landed.");
         } else if (++waiting > 60) {               // refused, out of power, or landed by itself
            finish("failed", "The thrusters are off, so autopilot stopped.");
         }
         return;
      }
      waiting = 0;
      sinceJump++;
      outOfGear();                                 // sprint alone decides how fast we go
      braking = 0;
      switch (mode) {
         case CLIMB -> {
            double off = height - p.getY() - p.getDeltaMovement().y * COAST;
            if (Math.abs(off) < 1.5 || (p.verticalCollision && ++stuck > 10)) {
               finish("auto", "Holding at y " + (int)height + ".");
            } else {
               lift(in, off);
            }
         }
         case LAND -> {
            in.shiftKeyDown = true;
            p.setXRot(Mth.lerp(0.05F, p.getXRot(), 12));   // look up from the ground again on the way in
         }
         case GO -> cruise(p, in);
         default -> {
         }
      }
   }

   private static void cruise(LocalPlayer p, Input in) {
      double dx = x - p.getX(), dz = z - p.getZ(), far = Math.hypot(dx, dz);
      double speed = p.getDeltaMovement().horizontalDistance();
      if (far < 3.0) {
         sprint(false);
         if (landAfter) {
            Link.show("Over " + place + ", landing.");
            begin(Mode.LAND);
         } else {
            finish("arrived", "Arrived at " + place + ".");
         }
         return;
      }
      if (far < best - 1) {
         best = far;
         stuck = 0;
      } else if (++stuck > 400) {
         finish("failed", "I can't get any closer to " + place + ".");
         return;
      }
      float yaw = (float)(Mth.atan2(dz, dx) * Mth.RAD_TO_DEG) - 90;
      float turn = Mth.wrapDegrees(yaw - p.getYRot());
      p.setYRot(p.getYRot() + Mth.clamp(turn, -9, 9));

      double want = cruiseHeight(p, dx / far, dz / far, Math.min(far, 40 + speed * 40));
      double off = want - p.getY();
      boolean blocked = p.horizontalCollision;
      boolean fast = Math.abs(turn) < 12 && far > 40 + speed * 22 && Math.abs(off) < 14 && !blocked;
      sprint(fast);
      // boosting flies where the pilot looks, so height is held by looking up or down a little
      float pitch = fast ? (float)Mth.clamp(-off * 1.6, -25, 25) : 0;
      p.setXRot(Mth.lerp(0.25F, p.getXRot(), pitch));
      if (blocked) {
         lift(in, 10);
      } else if (!fast) {
         lift(in, far < 24 && off < 0 ? 0 : off);    // coming in: landing does the going down
      } else {
         rising = false;
      }
      if (Math.abs(turn) < 60 && (off < 12 || speed > 0.8) && !(far < 12 && speed > far / 12)) {
         in.forwardImpulse = 1;
         in.up = true;
      }
   }

   /** High enough to clear what is ahead, below where this suit's thrusters ice up. */
   private static double cruiseHeight(LocalPlayer p, double ux, double uz, double ahead) {
      Level level = p.level();
      if (level.dimensionType().hasCeiling()) {
         return p.getY();                            // under a roof the height map is the roof
      }
      double top = level.getMinBuildHeight();
      for (double d = 0; d <= ahead; d += 6) {
         top = Math.max(top, level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(p.getX() + ux * d), Mth.floor(p.getZ() + uz * d)));
      }
      Suit suit = SuitHelper.active(p);
      double want = Math.max(top + 14, Math.min(p.getY(), top + 40));
      return suit != null && suit.iceAltitude > 0 ? Math.min(want, Math.max(top + 4, suit.iceAltitude - 12)) : want;
   }

   private static void lift(Input in, double off) {
      if (rising ? off < 0.5 : off < 2.5 || sinceJump < TAP_GAP) {
         if (rising) {
            sinceJump = 0;
         }
         rising = false;
         in.shiftKeyDown = off < -2.5;
      } else {
         rising = true;
         in.jumping = true;
      }
   }
}
