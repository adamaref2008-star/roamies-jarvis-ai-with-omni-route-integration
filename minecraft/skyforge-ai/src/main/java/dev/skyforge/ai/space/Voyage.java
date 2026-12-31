package dev.skyforge.ai.space;

import dev.skyforge.compat.Space;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/** The server's half of a flight to another planet. The suit itself is flown by the pilot's own game. */
public final class Voyage {
   private static final String UNTIL = "skyforge_voyage";

   private Voyage() {
   }

   public static void listen() {
      NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, (PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            Climate.tick(p);
            sky(p);
         }
      });
   }

   /** Where a climb was when the planet screen came up: closing it and climbing on still leads into orbit. */
   private static final java.util.Map<java.util.UUID, Double> ASKED = new java.util.HashMap<>();
   private static final java.util.Map<java.util.UUID, Gone> GONE = new java.util.HashMap<>();

   private record Gone(int left, net.minecraft.world.level.Level from) {
   }

   /** At the top of the sky. True: carry on into orbit. False: the pilot is being asked where to. */
   public static boolean leaves(ServerPlayer p) {
      if (on(p)) {
         return true;                                 // an assistant is flying and knows where
      }
      Double at = ASKED.get(p.getUUID());
      if (at != null) {
         if (!Stars.asking(p) && p.getY() > at + 8 && p.tickCount % 40 == 0) {
            PowerSystem.message(p, "Keep climbing for orbit, or dive to go home");
         }
         return !Stars.asking(p) && p.getY() > at + 60;
      }
      ASKED.put(p.getUUID(), p.getY());
      p.setDeltaMovement(net.minecraft.world.phys.Vec3.ZERO);
      p.hurtMarked = true;
      Stars.menu(p);
      return false;
   }

   private static void sky(ServerPlayer p) {
      Double at = ASKED.get(p.getUUID());
      if (at != null && !Stars.asking(p) && (p.getY() < Stars.ceiling() - 40 || Space.isOrbit(p.level()))) {
         ASKED.remove(p.getUUID());
      }
      Gone gone = GONE.get(p.getUUID());
      if (gone != null) {
         if (gone.left > 0) {
            GONE.put(p.getUUID(), new Gone(gone.left - 1, gone.from));
         } else {                                     // there: say so, and keep the thrusters lit on the way in
            GONE.remove(p.getUUID());
            Suit suit = SuitHelper.active(p);
            if (suit != null && SuitHelper.powered(p) && !p.onGround() && p.level() != gone.from) {
               PowerSystem.data(p).flying = true;
               String name = Stars.world(p.level());
               PowerSystem.message(p, "Welcome to " + (name.isEmpty() ? "a new world" : Character.toUpperCase(name.charAt(0)) + name.substring(1)) + ". Dive to land.");
            }
         }
      }
   }

   public static boolean asked(net.minecraft.world.entity.player.Player p) {
      return ASKED.containsKey(p.getUUID());
   }

   /** They picked one. */
   public static void chosen(net.minecraft.world.entity.player.Player p) {
      if (p instanceof ServerPlayer && asked(p)) {
         p.getPersistentData().putInt("skyforge_travel_cooldown", 200);
         GONE.put(p.getUUID(), new Gone(5, p.level()));
      }
   }

   /** How far the suit someone is wearing goes: 0 without a sealed one, everywhere in creative. */
   public static int reach(net.minecraft.world.entity.player.Player p) {
      Suit suit = SuitHelper.active(p);
      return suit == null || !Space.sealed(p) ? 0 : p.isCreative() ? 100 : suit.spaceTier();
   }

   static boolean on(ServerPlayer p) {
      return p.getPersistentData().getLong(UNTIL) > p.server.getTickCount();
   }

   /** Null when this suit can go there, else what is wrong. Works on both sides. */
   public static String refuse(net.minecraft.world.entity.player.Player p, String to) {
      if (!Stars.here()) {
         return "Flying to other planets needs the Ad Astra mod.";
      }
      Space.Destination d = find(to);
      if (d == null) {
         return "I know these: " + String.join(", ", Space.DESTINATIONS.stream().map(Space.Destination::name).toList()) + ".";
      }
      Suit suit = SuitHelper.active(p);
      if (suit == null || !SuitHelper.powered(p)) {
         return "That needs a powered suit on.";
      }
      if (suit.spaceTier() == 0) {
         return suit.displayName + " isn't built for space. Nova, Tempest, Umbra, Swarm, Colossus, Vanguard, Warden and Lifeline are.";
      }
      if (!Space.sealed(p)) {
         return "All four pieces have to be on, or there is no air up there.";
      }
      if (suit.spaceTier() < d.tier()) {
         return d.name() + " is too far for " + suit.displayName + ". Nova and Tempest reach every planet.";
      }
      String now = Stars.world(p.level());
      return now.isEmpty() ? "We can't reach the sky from this dimension." : now.equalsIgnoreCase(d.name()) && !Space.isOrbit(p.level()) ? "We are already on " + d.name() + "." : null;
   }

   public static Space.Destination find(String name) {
      for (Space.Destination d : Space.DESTINATIONS) {
         if (d.name().equalsIgnoreCase(name.strip())) {
            return d;
         }
      }
      return null;
   }

   /** "start" before the climb, "land" once over the right planet. */
   public static String asked(ServerPlayer p, String stage, String to) {
      if (stage.equals("land")) {
         return Space.sealed(p) && Stars.descend(p) ? "Entering the atmosphere." : "There is nothing below to land on.";
      }
      String no = refuse(p, to);
      if (no != null) {
         return no;
      }
      p.getPersistentData().putLong(UNTIL, p.server.getTickCount() + 2400);
      PowerSystem.message(p, "Course set for " + find(to).name());
      return "Course set for " + find(to).name() + ".";
   }
}
