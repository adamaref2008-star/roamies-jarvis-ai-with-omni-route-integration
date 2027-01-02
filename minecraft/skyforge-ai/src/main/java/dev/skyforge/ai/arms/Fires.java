package dev.skyforge.ai.arms;

import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;

/** The colours picked for a suit's primary and secondary fire. */
public final class Fires {
   private Fires() {
   }

   /** -1 when none was picked, and the shot keeps the colour it always had. */
   public static int picked(Suit suit, boolean second) {
      Blueprint b = Forge.of(suit);
      return b == null ? -1 : second ? b.fireTwo : b.fireOne;
   }

   private static boolean second(ServerPlayer p, Suit suit) {
      return suit.weapons.size() > 1 && PowerSystem.data(p).weaponIndex % suit.weapons.size() == 1;
   }

   /** For the suit's ordinary weapons. */
   public static int of(ServerPlayer p, int other) {
      Suit suit = SuitHelper.active(p);
      int rgb = suit == null ? -1 : picked(suit, second(p, suit));
      return rgb < 0 ? other : rgb;
   }

   /** For a nano gun, which is the primary fire whatever weapon the suit would have had in its place. */
   public static int gun(ServerPlayer p, int other) {
      Suit suit = SuitHelper.active(p);
      int rgb = suit == null ? -1 : picked(suit, Second.held(p));
      return rgb < 0 ? other : rgb;
   }

   /** Only the blaster's shots, the cutting beam and the cannon: powers keep their own light. */
   public static BeamPayload tint(ServerPlayer p, BeamPayload b) {
      Suit suit = SuitHelper.active(p);
      Blueprint k = suit == null ? null : Forge.of(suit);
      if (k == null || b.color() != k.glow || !dev.skyforge.ai.motion.Charge.fired(b.width())) {
         return b;
      }
      int rgb = of(p, b.color());
      return rgb == b.color() ? b : new BeamPayload(b.from(), b.to(), rgb, b.width(), b.impact());
   }
}
