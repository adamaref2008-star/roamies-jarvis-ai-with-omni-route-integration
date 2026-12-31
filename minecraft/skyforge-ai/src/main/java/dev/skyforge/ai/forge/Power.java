package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

/** One mechanic: when it happens, what it does, how hard, and what it costs. */
public record Power(String name, String trigger, String where, List<String> effects, int strength, int radius, int seconds,
                    float cooldown, int energy) {
   /** Held conditions run once a second for as long as they last; the others happen once each time. */
   public static final Set<String> HELD = Set.of("always", "flying", "boosting", "sneaking", "in_water", "at_night", "on_fire");
   public static final Set<String> MOMENTS = Set.of("key", "hit", "hurt", "kill", "landing", "jump", "low_health");
   public static final Set<String> HARM = Set.of("shockwave", "lightning", "explosion", "freeze", "burn", "drain", "poison", "wither",
      "weaken", "blind", "slow", "lift", "pull", "push", "missiles", "reveal",
      "blackout", "hush", "flares", "scatter", "hurl", "sunbeam", "grip", "edge");
   public static final Set<String> HELP = Set.of("heal", "shield", "regeneration", "speed", "haste", "strength", "resistance", "high_jump",
      "invisible", "night_vision", "water_breathing", "fireproof", "slow_fall", "blink", "dash", "repair", "recharge", "cool", "magnet",
      "deflect", "guardian", "mine", "grow", "veil", "tether", "torch", "cutter", "swing", "climb", "laststand", "resize", "mirage", "strider", "goliath");

   static Power read(JsonObject in) {
      Spec s = new Spec(in);
      List<String> effects = s.words("effects").stream().filter(e -> HARM.contains(e) || HELP.contains(e)).distinct().limit(3).collect(Collectors.toList());
      if (effects.isEmpty()) {
         return null;
      }
      String trigger = s.word("trigger", "key");
      if (!HELD.contains(trigger) && !MOMENTS.contains(trigger)) {
         trigger = "key";
      }
      boolean held = HELD.contains(trigger);
      int strength = (int)s.number("strength", 5, 1, 10);
      String where = s.word("where", effects.stream().anyMatch(HARM::contains) ? "around" : "self");
      if (!Set.of("self", "around", "aim").contains(where)) {
         where = "around";
      }
      // strong things can't be free or endless, whatever was asked for
      float rest = held ? 1 : 0.5F + strength * 0.25F * effects.size();
      int least = held ? effects.size() : strength * 3 * effects.size();
      return new Power(s.title("name", "Unnamed power", 28), trigger, where, List.copyOf(effects), strength, (int)s.number("radius", 6, 1, 16),
         (int)s.number("seconds", 5, 1, 30), (float)s.number("cooldown", rest * 2, rest, 120), (int)s.number("energy", least * 2, least, 600));
   }

   JsonObject write() {
      JsonObject o = new JsonObject();
      o.addProperty("name", name);
      o.addProperty("trigger", trigger);
      o.addProperty("where", where);
      JsonArray a = new JsonArray();
      effects.forEach(a::add);
      o.add("effects", a);
      o.addProperty("strength", strength);
      o.addProperty("radius", radius);
      o.addProperty("seconds", seconds);
      o.addProperty("cooldown", cooldown);
      o.addProperty("energy", energy);
      return o;
   }

   public String when() {
      return switch (trigger) {
         case "key" -> "on key";
         case "hit" -> "when you hit";
         case "hurt" -> "when hurt";
         case "kill" -> "on a kill";
         case "low_health" -> "at low health";
         case "flying", "boosting", "sneaking" -> "while " + trigger;
         case "landing" -> "on landing";
         case "jump" -> "when you jump";
         case "always" -> "all the time";
         default -> trigger.replace('_', ' ');
      };
   }
}
