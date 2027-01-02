package dev.skyforge.ai.heart;

import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** What the pilot's own game knows about the link. */
public final class RemoteState {
   private static RemoteLink now = new RemoteLink(false, true, 0, 0, 0);
   /** Ticks since it opened or closed, for the picture breaking up. */
   static int since = 100;

   private RemoteState() {
   }

   static void take(RemoteLink link) {
      if (link.on() != now.on()) {
         since = 0;
      }
      now = link;
   }

   static void clear() {
      now = new RemoteLink(false, true, 0, 0, 0);
      since = 100;
   }

   public static boolean on() {
      return now.on();
   }

   public static String words(Player p) {
      return now.same() ? "Remote: " + Math.round(p.position().distanceTo(new Vec3(now.x(), now.y(), now.z()))) + " m from you" : "Remote: another world";
   }
}
