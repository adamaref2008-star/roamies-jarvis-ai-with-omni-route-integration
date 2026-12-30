package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.util.Mth;

/** Reads what was asked for and keeps every number inside what the game can take. */
final class Spec {
   final JsonObject in;

   Spec(JsonObject in) {
      this.in = in;
   }

   double number(String key, double other, double low, double high) {
      try {
         double v = in.has(key) ? in.get(key).getAsDouble() : other;
         return Double.isFinite(v) ? Mth.clamp(v, low, high) : other;
      } catch (RuntimeException e) {
         return other;
      }
   }

   boolean flag(String key) {
      try {
         return in.has(key) && in.get(key).getAsBoolean();
      } catch (RuntimeException e) {
         return false;
      }
   }

   String word(String key, String other) {
      try {
         String s = in.has(key) ? in.get(key).getAsString().strip().toLowerCase(Locale.ROOT).replace(' ', '_') : "";
         return s.isEmpty() ? other : s;
      } catch (RuntimeException e) {
         return other;
      }
   }

   String title(String key, String other, int most) {
      try {
         String s = in.has(key) ? in.get(key).getAsString().replaceAll("[\\p{Cntrl}§]", "").strip() : "";
         return s.isEmpty() ? other : s.substring(0, Math.min(most, s.length())).strip();
      } catch (RuntimeException e) {
         return other;
      }
   }

   int colour(String key, int other) {
      try {
         return Integer.parseInt(in.get(key).getAsString().strip().replace("#", ""), 16) & 0xFFFFFF;
      } catch (RuntimeException e) {
         return other;
      }
   }

   List<String> words(String key) {
      List<String> out = new ArrayList<>();
      if (in.has(key) && in.get(key).isJsonArray()) {
         for (JsonElement e : in.getAsJsonArray(key)) {
            if (e.isJsonPrimitive()) {
               out.add(e.getAsString().strip().toLowerCase(Locale.ROOT).replace(' ', '_'));
            }
         }
      } else if (in.has(key) && in.get(key).isJsonPrimitive()) {
         out.add(word(key, ""));
      }
      return out;
   }

   List<Power> powers(int most) {
      List<Power> out = new ArrayList<>();
      if (in.has("powers") && in.get("powers").isJsonArray()) {
         for (JsonElement e : in.getAsJsonArray("powers")) {
            Power p = e.isJsonObject() ? Power.read(e.getAsJsonObject()) : null;
            if (p != null && out.size() < most) {
               out.add(p);
            }
         }
      }
      return List.copyOf(out);
   }

   static JsonArray list(Iterable<Power> powers) {
      JsonArray a = new JsonArray();
      powers.forEach(p -> a.add(p.write()));
      return a;
   }

   static String hex(int colour) {
      return String.format("#%06X", colour & 0xFFFFFF);
   }
}
