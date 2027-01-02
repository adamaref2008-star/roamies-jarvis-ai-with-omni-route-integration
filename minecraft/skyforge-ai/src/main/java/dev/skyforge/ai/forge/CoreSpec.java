package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import java.util.List;

/** A power core made during play: it changes how the suit it sits in runs. */
public final class CoreSpec {
   public static final List<String> SHAPES = List.of("classic", "circle", "triangle", "hexagon", "diamond", "star", "square"), DESIGNS = List.of("stone", "rings", "spokes", "coils", "vortex", "web", "orbits");
   public final String name, story;
   /** The designed nano suit that lives in it, by name, or empty. */
   public final String suit;
   /** The outline of its frame, and the pattern of light inside. "classic" is the floating crystal. */
   public final String shape, design;
   public final int tier, colour;
   public final float capacity, recharge, cooling;

   CoreSpec(JsonObject in) {
      Spec s = new Spec(in);
      name = s.title("name", "Unnamed core", 24);
      story = s.title("story", "", 140);
      suit = s.title("suit", "", 24);
      shape = one(s.word("shape", "classic"), SHAPES);
      design = one(s.word("design", "stone"), DESIGNS);
      tier = (int)s.number("tier", 3, 1, 4);
      colour = s.colour("colour", s.colour("glow", 0x7FE8FF));
      capacity = (float)s.number("capacity", 1.5, 0.5, 4);
      recharge = (float)s.number("recharge", 1.5, 0.5, 5);
      cooling = (float)s.number("cooling", 1, 0, 5);
   }

   private static String one(String word, List<String> of) {
      String w = word.equals("round") || word.equals("circular") || word.equals("ring") ? "circle" : word.equals("triangular") ? "triangle" : word.equals("hex") || word.equals("hexagonal") ? "hexagon" : word;
      return of.contains(w) ? w : of.get(0);
   }

   public boolean shaped() {
      return !shape.equals("classic");
   }

   JsonObject write() {
      JsonObject o = new JsonObject();
      o.addProperty("name", name);
      o.addProperty("story", story);
      if (!suit.isEmpty()) {
         o.addProperty("suit", suit);
      }
      o.addProperty("shape", shape);
      o.addProperty("design", design);
      o.addProperty("tier", tier);
      o.addProperty("colour", Spec.hex(colour));
      o.addProperty("capacity", capacity);
      o.addProperty("recharge", recharge);
      o.addProperty("cooling", cooling);
      return o;
   }

   public List<String> facts() {
      List<String> out = new java.util.ArrayList<>();
      if (!suit.isEmpty()) {
         out.add("Nano suit inside: " + suit);
      }
      if (shaped()) {
         out.add(Character.toUpperCase(shape.charAt(0)) + shape.substring(1) + " with " + design);
      }
      out.addAll(List.of("Capacity x" + capacity, "Recharge x" + recharge, "Cooling " + cooling, "Runs " + (tier >= 3 ? "every suit" : tier == 2 ? "all but nano suits" : "basic suits")));
      return out;
   }
}
