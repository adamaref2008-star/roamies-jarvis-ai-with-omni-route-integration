package dev.skyforge.ai.view;

import dev.skyforge.client.SuitRender;
import dev.skyforge.suit.Suit;
import java.util.LinkedHashMap;
import java.util.Map;
import net.neoforged.neoforge.common.ModConfigSpec;

/** What the player chose to see: parts of the helmet display, its colour, and how many effects. */
public final class Look {
   public enum Quality {
      LOW("Low", 0.25F), MEDIUM("Medium", 0.6F), HIGH("High", 1), CINEMATIC("Cinematic", 1.7F);

      public final String label;
      /** How many sparks and puffs, next to the usual. */
      public final float much;

      Quality(String label, float much) {
         this.label = label;
         this.much = much;
      }
   }

   public static final ModConfigSpec SPEC;
   public static final Map<String, ModConfigSpec.BooleanValue> PARTS = new LinkedHashMap<>();
   public static final ModConfigSpec.BooleanValue FLIGHT, CORE, RADAR, COMPASS, KEYS, BODY, PLACE, INCOMING, BROKEN, OWN, UPDATES;
   public static final ModConfigSpec.EnumValue<Quality> QUALITY;

   static {
      ModConfigSpec.Builder b = new ModConfigSpec.Builder();
      FLIGHT = part(b, "flightPanel", "Flight panel");
      CORE = part(b, "corePanel", "Core and weapons");
      RADAR = part(b, "radar", "Radar");
      COMPASS = part(b, "compass", "Compass");
      KEYS = part(b, "keyHints", "Key hints");
      BODY = part(b, "suitCondition", "Suit condition");
      PLACE = part(b, "coordinates", "Coordinates");
      INCOMING = part(b, "incomingWarning", "Incoming shots");
      BROKEN = part(b, "damageOnGlass", "Cracks and static");
      OWN = part(b, "suitColours", "Suit's own colours");
      QUALITY = b.comment("How many sparks, puffs and scraps: LOW, MEDIUM, HIGH or CINEMATIC").defineEnum("effects", Quality.HIGH);
      UPDATES = b.comment("Look for a newer Skyforge when the game starts and get it ready for the next start").define("automaticUpdates", true);
      SPEC = b.build();
   }

   private Look() {
   }

   private static ModConfigSpec.BooleanValue part(ModConfigSpec.Builder b, String key, String label) {
      ModConfigSpec.BooleanValue v = b.define(key, true);
      PARTS.put(label, v);
      return v;
   }

   public static float much() {
      return SPEC.isLoaded() ? QUALITY.get().much : 1;
   }

   /** The display's main colour in this suit: its own light, pale enough to read. */
   static int colour(Suit suit) {
      int c = OWN.get() ? SuitRender.glowColor(suit) : 0x63D8FF;
      int r = c >> 16 & 255, g = c >> 8 & 255, b = c & 255, top = Math.max(1, Math.max(r, Math.max(g, b)));
      r = 60 + r * 195 / top;
      g = 60 + g * 195 / top;
      b = 60 + b * 195 / top;
      return r << 16 | g << 8 | b;
   }
}
