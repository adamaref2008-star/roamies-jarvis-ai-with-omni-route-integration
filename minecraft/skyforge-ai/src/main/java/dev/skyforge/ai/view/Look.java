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
   public static final ModConfigSpec.BooleanValue FLIGHT, CORE, RADAR, COMPASS, KEYS, BODY, PLACE, INCOMING, BROKEN, OWN, UPDATES, MOVES;
   /** How the flight looks on this screen: changes to the pose, never to how fast anyone flies. */
   public static final ModConfigSpec.DoubleValue LEGS, ARMS, TILT, BANK, FIRE, SOFT, RIGHT_SWING, LEFT_SWING, RIGHT_UP, LEFT_UP;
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
      MOVES = b.comment("Play the suits' own flight animation. Off leaves the body to the game and to other mods").define("flightAnimation", true);
      LEGS = b.comment("Degrees each leg is moved outwards in flight").defineInRange("flightLegs", 0.0, -10, 20);
      ARMS = b.comment("Degrees each arm is moved outwards in flight").defineInRange("flightArms", 0.0, -20, 40);
      TILT = b.comment("How far the body leans forward in flight, 1 is the usual").defineInRange("flightTilt", 1.0, 0, 1.3);
      BANK = b.comment("How far the body leans into turns, 1 is the usual").defineInRange("flightBank", 1.0, 0, 2);
      FIRE = b.comment("Size of the jet flames, 1 is the usual").defineInRange("flightFire", 1.0, 0.2, 2);
      SOFT = b.comment("How quickly the body follows, 1 is the usual, less is softer").defineInRange("flightQuickness", 1.0, 0.4, 2);
      RIGHT_SWING = b.comment("Degrees the right leg is swung up behind in flight, less than 0 swings it down and forwards").defineInRange("flightRightLegSwing", 0.0, -45, 45);
      LEFT_SWING = b.comment("The same for the left leg").defineInRange("flightLeftLegSwing", 0.0, -45, 45);
      RIGHT_UP = b.comment("How far the right leg is moved up in flight, in sixteenths of a block").defineInRange("flightRightLegHeight", 0.0, -4, 4);
      LEFT_UP = b.comment("The same for the left leg").defineInRange("flightLeftLegHeight", 0.0, -4, 4);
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

   public static float of(ModConfigSpec.DoubleValue v) {
      return SPEC.isLoaded() ? v.get().floatValue() : v.getDefault().floatValue();
   }

   public static boolean moves() {
      return !SPEC.isLoaded() || MOVES.get();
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
