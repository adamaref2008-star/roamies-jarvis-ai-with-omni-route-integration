package dev.skyforge.ai.arms;

import dev.skyforge.net.Action;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.server.level.ServerPlayer;

/** The secondary fire: a suit's second weapon, on its own key. The first one is back in hand the moment the key is let go. */
public final class Second {
   private static final Map<ServerPlayer, Integer> WAS = new WeakHashMap<>();

   private Second() {
   }

   static boolean held(ServerPlayer p) {
      return WAS.containsKey(p);
   }

   public static String press(ServerPlayer p, boolean down) {
      SuitData d = PowerSystem.data(p);
      if (!down) {
         Integer was = WAS.remove(p);
         if (was != null) {
            PowerSystem.handle(p, Action.FIRE_RELEASE, 0);
            d.weaponIndex = was;
         }
         return "";
      }
      Suit suit = SuitHelper.active(p);
      if (suit == null || WAS.containsKey(p)) {
         return "";
      }
      if (suit.weapons.size() < 2) {
         return suit.displayName + " has no secondary fire. Pick one in the Suit Printer";
      }
      WAS.put(p, d.weaponIndex % suit.weapons.size() == 1 ? 0 : d.weaponIndex);
      d.weaponIndex = 1;
      PowerSystem.handle(p, Action.FIRE_PRESS, 0);
      return "";
   }
}
