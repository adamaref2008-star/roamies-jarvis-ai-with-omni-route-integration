package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import java.util.List;

/** A power core made during play: it changes how the suit it sits in runs, and can bring powers with it. */
public final class CoreSpec {
   public final String name, story;
   /** The designed nano suit that lives in it, by name, or empty. */
   public final String suit;
   public final int tier, colour;
   public final float capacity, recharge, cooling;
   public final List<Power> powers;

   CoreSpec(JsonObject in) {
      Spec s = new Spec(in);
      name = s.title("name", "Unnamed core", 24);
      story = s.title("story", "", 140);
      suit = s.title("suit", "", 24);
      tier = (int)s.number("tier", 3, 1, 4);
      colour = s.colour("colour", s.colour("glow", 0x7FE8FF));
      capacity = (float)s.number("capacity", 1.5, 0.5, 4);
      recharge = (float)s.number("recharge", 1.5, 0.5, 5);
      cooling = (float)s.number("cooling", 1, 0, 5);
      powers = s.powers(3);
   }

   JsonObject write() {
      JsonObject o = new JsonObject();
      o.addProperty("name", name);
      o.addProperty("story", story);
      if (!suit.isEmpty()) {
         o.addProperty("suit", suit);
      }
      o.addProperty("tier", tier);
      o.addProperty("colour", Spec.hex(colour));
      o.addProperty("capacity", capacity);
      o.addProperty("recharge", recharge);
      o.addProperty("cooling", cooling);
      o.add("powers", Spec.list(powers));
      return o;
   }

   public List<String> facts() {
      List<String> out = new java.util.ArrayList<>();
      if (!suit.isEmpty()) {
         out.add("Nano suit inside: " + suit);
      }
      out.addAll(List.of("Capacity x" + capacity, "Recharge x" + recharge, "Cooling " + cooling, "Runs " + (tier >= 3 ? "every suit" : tier == 2 ? "all but nano suits" : "basic suits")));
      return out;
   }
}
