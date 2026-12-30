package dev.skyforge.ai;

import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.ai.space.Stars;
import dev.skyforge.ai.space.Voyage;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.compat.Space;
import dev.skyforge.net.Action;
import dev.skyforge.registry.ModContent;
import com.google.gson.JsonObject;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.Input;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;

/** Flies the suit to another planet: out of the sky, across, and down again. Any movement key takes it back. */
public final class Trip {
   private enum Leg { OFF, CLIMB, ORBIT, JUMP, DROP }

   private static Leg leg = Leg.OFF;
   private static String to = "";
   private static int clock, flash;

   private Trip() {
   }

   static boolean on() {
      return leg != Leg.OFF;
   }

   static String doing() {
      return switch (leg) {
         case CLIMB -> "climbing out of the sky, bound for " + to;
         case ORBIT -> "in orbit, lining up for " + to;
         case JUMP -> "jumping to " + to;
         case DROP -> "entering the sky of " + to;
         default -> "off";
      };
   }

   public static String start(LocalPlayer p, String name) {
      String no = Voyage.refuse(p, name);
      if (no != null) {
         return say(no);
      }
      if (!Space.isOrbit(p.level()) && !p.level().canSeeSky(p.blockPosition().above())) {
         return say("There is something over our heads. Step out under the open sky first.");
      }
      Autopilot.stop();
      to = Voyage.find(name).name();
      if (!FlightController.flying(p)) {
         FlightController.send(Action.TOGGLE_FLIGHT);
      }
      ask("start", to);
      next(Space.isOrbit(p.level()) ? Leg.ORBIT : Leg.CLIMB);
      return say("Course set for " + to + ". Hands off, I have the controls.");
   }

   private static String say(String text) {
      Link.show(text);
      return text;
   }

   private static void ask(String stage, String name) {
      JsonObject o = new JsonObject();
      o.addProperty("op", "voyage");
      o.addProperty("stage", stage);
      o.addProperty("name", name);
      ForgeClient.ask(-1, o);
   }

   private static void next(Leg l) {
      leg = l;
      clock = 0;
   }

   static boolean stop() {
      boolean was = on();
      if (was) {
         leg = Leg.OFF;
         Autopilot.sprint(false);
      }
      return was;
   }

   private static void end(String kind, String text) {
      stop();
      Link.show(text);
      Link.send(kind, text);
   }

   static void steer(LocalPlayer p, Input in) {
      if (in.forwardImpulse != 0 || in.leftImpulse != 0 || in.jumping || in.shiftKeyDown) {
         end("auto", "You have the controls. The trip to " + to + " is off.");
         return;
      }
      clock++;
      boolean orbit = Space.isOrbit(p.level()), there = Stars.world(p.level()).equalsIgnoreCase(to);
      if (!FlightController.flying(p)) {
         if (clock == 45) {                        // the thrusters can drop out while a world loads
            FlightController.send(Action.TOGGLE_FLIGHT);
         } else if (clock > 160) {
            end("failed", "The thrusters are off, so the trip to " + to + " is off too.");
         }
         return;
      }
      switch (leg) {
         case CLIMB -> {
            if (orbit) {
               Autopilot.sprint(false);
               Link.show("We are out. Look at that.");
               next(Leg.ORBIT);
            } else if (clock > 1500 || p.verticalCollision && clock > 40) {
               end("failed", "I can't get us up there. Something is in the way.");
            } else {
               p.setXRot(Mth.lerp(0.12F, p.getXRot(), -87));
               in.forwardImpulse = 1;
               in.up = true;
               // straight up on the jets first, then everything they have
               Autopilot.sprint(clock > 14 && ClientState.status.heat() < 90);
               if (clock <= 14) {
                  in.forwardImpulse = 0;
                  in.jumping = true;
               }
            }
         }
         case ORBIT -> {
            p.setXRot(Mth.lerp(0.06F, p.getXRot(), 22));
            p.setYRot(p.getYRot() + 0.5F);
            if (clock > 70) {
               if (there) {
                  next(Leg.DROP);
               } else {
                  FlightController.send(Action.NAVIGATE, Space.DESTINATIONS.indexOf(Voyage.find(to)));
                  warp(p);
                  next(Leg.JUMP);
               }
            }
         }
         case JUMP -> {
            if (there) {
               Link.show(to + " is right below us.");
               next(Leg.DROP);
            } else if (clock > 120) {
               end("failed", "The jump didn't take. It needs a fifth of the core's power.");
            }
         }
         case DROP -> {
            if (!orbit) {
               String arrived = "Welcome to " + to + ". Bringing us down.";
               stop();
               Autopilot.land(p);
               Link.show(arrived);
               Link.send("arrived", "They have just arrived at " + to + " and the suit is landing.");
            } else if (clock > 60) {
               p.setXRot(Mth.lerp(0.1F, p.getXRot(), 75));
               if (clock % 80 == 0) {
                  ask("land", to);
               }
               if (clock > 400) {
                  end("failed", "I can't find a way down. Dive with sneak instead.");
               }
            }
         }
         default -> {
         }
      }
   }

   private static void warp(LocalPlayer p) {
      flash = 60;
      p.level().playLocalSound(p.getX(), p.getY(), p.getZ(), ModContent.BOOM.get(), SoundSource.PLAYERS, 1, 0.5F, false);
   }

   static void tick() {
      flash = Math.max(0, flash - 1);
   }

   /** Stars stretching into lines round the edge of the view. */
   public static void draw(GuiGraphics g, DeltaTracker delta) {
      if (flash == 0) {
         return;
      }
      float t = 60 - flash + delta.getGameTimeDeltaPartialTick(false), k = Mth.sin(Mth.clamp(t / 60, 0, 1) * Mth.PI);
      float cx = g.guiWidth() / 2F, cy = g.guiHeight() / 2F, far = (float)Math.hypot(cx, cy);
      java.util.Random r = new java.util.Random(9);
      for (int i = 0; i < 130; i++) {
         float a = r.nextFloat() * Mth.TWO_PI, at = (r.nextFloat() + t * (0.012F + r.nextFloat() * 0.03F)) % 1;
         float from = far * (0.12F + at * at), long_ = far * 0.34F * k * (0.2F + at), c = Mth.cos(a), s = Mth.sin(a);
         int rgb = r.nextInt(3) == 0 ? 0xFFD8B0 : 0xBFE6FF;
         Ink.line(g, cx + c * from, cy + s * from, cx + c * (from + long_), cy + s * (from + long_), 0.5F + at * 1.8F, (int)(200 * k * Math.min(1, at * 3)) << 24 | rgb);
      }
      if (t > 26 && t < 44) {
         g.fill(0, 0, g.guiWidth(), g.guiHeight(), (int)(210 * Mth.sin((t - 26) / 18 * Mth.PI)) << 24 | 0xDDF2FF);
      }
   }
}
