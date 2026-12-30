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
         }
      });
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
