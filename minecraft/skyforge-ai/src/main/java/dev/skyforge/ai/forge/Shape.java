package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import net.minecraft.util.Mth;

/** A body made from nothing: a plain shell, up to 96 plates and fins on it, and small paintings on the face, chest and back. */
public final class Shape {
   private static final Set<String> PLACES = Set.of("head", "body", "arms", "legs", "right_arm", "left_arm", "right_leg", "left_leg", "wings", "wingtips");
   private static final Set<String> SHELLS = Set.of("head", "body", "waist", "arms", "legs", "boots");
   private static final String PAINTS = "psadg123";
   public final List<Plate> plates = new ArrayList<>();
   public final float bulk;
   /** A body drawn in closer than the wearer's own: narrow limbs, a waist, a smaller helmet. */
   public final boolean lean;
   public final List<String> face, chest, back;
   /** Paint for every side of every part ("arm_front", "leg_side"...), read from a picture. Flanks start at the front edge. */
   public final java.util.Map<String, List<String>> skin = new java.util.HashMap<>();
   /** Straight Minecraft boxes instead of a body with curves. */
   public final boolean square;
   /** Whose small parts it wears, when it is one of the suits that come with the mod. */
   public final String kit;
   private final JsonObject shell = new JsonObject();
   private final String frame;

   /** Sizes are in pixels, sixteen to a block. Limb plates are measured from the limb's own top centre, outer side negative; wings from where they join the back, tips from
    * the end of the wing, eleven pixels out. */
   public record Plate(String on, float x, float y, float z, float w, float h, float d, char paint, float rx, float ry, float rz, boolean mirror) {
   }

   Shape(JsonObject in) {
      Spec s = new Spec(in);
      String f = s.word("frame", "standard");
      frame = Set.of("lean", "slim", "standard", "heavy").contains(f) ? f : "standard";
      lean = frame.equals("lean");
      bulk = lean ? 0.06F : frame.equals("slim") ? 0.14F : frame.equals("heavy") ? 0.95F : 0.42F;
      face = grid(in, "face");
      chest = grid(in, "chest");
      back = grid(in, "back");
      square = s.flag("square");
      kit = in.has("kit") && in.get("kit").isJsonPrimitive() ? in.get("kit").getAsString() : "";
      if (in.has("skin") && in.get("skin").isJsonObject()) {
         for (String part : new String[]{"head", "body", "arm", "leg"}) {
            for (String side : new String[]{"_front", "_side", "_back"}) {
               List<String> g = grid(in.getAsJsonObject("skin"), part + side);
               if (!g.isEmpty()) {
                  skin.put(part + side, g);
               }
            }
         }
      }
      if (in.has("shell") && in.get("shell").isJsonObject()) {
         in.getAsJsonObject("shell").entrySet().forEach(e -> {
            if (SHELLS.contains(e.getKey()) && e.getValue().isJsonPrimitive()) {
               shell.addProperty(e.getKey(), String.valueOf(paint(e.getValue().getAsString())));
            }
         });
      }
      if (in.has("parts") && in.get("parts").isJsonArray()) {
         for (JsonElement e : in.getAsJsonArray("parts")) {
            if (e.isJsonObject() && plates.size() < 96) {
               plate(new Spec(e.getAsJsonObject()));
            }
         }
      }
   }

   private void plate(Spec s) {
      String on = s.word("on", "body").replace("torso", "body").replace("helmet", "head");
      float[] b = numbers(s.in, "box", 6), t = numbers(s.in, "turn", 3);
      if (!PLACES.contains(on) || b == null) {
         return;
      }
      float w = Mth.clamp(Math.abs(b[3]), 0.3F, 14), h = Mth.clamp(Math.abs(b[4]), 0.3F, 15), d = Mth.clamp(Math.abs(b[5]), 0.3F, 14);
      if (w + d > 16) {                            // a swatch of paint is this wide
         float k = 16 / (w + d);
         w *= k;
         d *= k;
      }
      h = Math.min(h, 16 - d < 0.3F ? 0.3F : 16 - d);
      plates.add(new Plate(on, Mth.clamp(b[0], -14, 14), Mth.clamp(b[1], -18, 14), Mth.clamp(b[2], -14, 14), w, h, d, paint(s.word("paint", "primary")),
         t == null ? 0 : Mth.clamp(t[0], -90, 90), t == null ? 0 : Mth.clamp(t[1], -90, 90), t == null ? 0 : Mth.clamp(t[2], -90, 90), s.flag("mirror")));
   }

   private static float[] numbers(JsonObject o, String key, int count) {
      if (!o.has(key) || !o.get(key).isJsonArray() || o.getAsJsonArray(key).size() != count) {
         return null;
      }
      float[] out = new float[count];
      for (int i = 0; i < count; i++) {
         try {
            out[i] = o.getAsJsonArray(key).get(i).getAsFloat();
         } catch (RuntimeException e) {
            return null;
         }
         if (!Float.isFinite(out[i])) {
            return null;
         }
      }
      return out;
   }

   private static char paint(String word) {
      char c = word.isBlank() ? 'p' : word.strip().toLowerCase(Locale.ROOT).charAt(0);
      return PAINTS.indexOf(c) < 0 ? 'p' : c;
   }

   private static List<String> grid(JsonObject in, String key) {
      List<String> out = new ArrayList<>();
      if (in.has(key) && in.get(key).isJsonArray()) {
         for (JsonElement e : in.getAsJsonArray(key)) {
            if (e.isJsonPrimitive() && out.size() < 32) {
               String row = e.getAsString().toLowerCase(Locale.ROOT).replaceAll("[^psadg123.]", ".");
               if (!row.isEmpty()) {
                  out.add(row.substring(0, Math.min(32, row.length())));
               }
            }
         }
      }
      return List.copyOf(out);
   }

   /** The paint at a spot of a small painting, both from 0 to 1; '.' leaves the shell showing. */
   public static char at(List<String> grid, float u, float v) {
      if (grid.isEmpty()) {
         return '.';
      }
      String row = grid.get(Mth.clamp((int)(v * grid.size()), 0, grid.size() - 1));
      return row.charAt(Mth.clamp((int)(u * row.length()), 0, row.length() - 1));
   }

   public char shell(String place) {
      return shell.has(place) ? shell.get(place).getAsString().charAt(0) : place.equals("waist") ? 'd' : 'p';
   }

   void write(JsonObject o) {
      o.addProperty("frame", frame);
      o.add("shell", shell);
      JsonArray all = new JsonArray();
      for (Plate p : plates) {
         JsonObject k = new JsonObject();
         k.addProperty("on", p.on);
         k.add("box", list(p.x, p.y, p.z, p.w, p.h, p.d));
         k.addProperty("paint", String.valueOf(p.paint));
         if (p.rx != 0 || p.ry != 0 || p.rz != 0) {
            k.add("turn", list(p.rx, p.ry, p.rz));
         }
         if (p.mirror) {
            k.addProperty("mirror", true);
         }
         all.add(k);
      }
      o.add("parts", all);
      o.add("face", lines(face));
      o.add("chest", lines(chest));
      o.add("back", lines(back));
      o.addProperty("square", square);
      o.addProperty("kit", kit);
      JsonObject k = new JsonObject();
      skin.forEach((name, g) -> k.add(name, lines(g)));
      o.add("skin", k);
   }

   private static JsonArray list(float... v) {
      JsonArray a = new JsonArray();
      for (float f : v) {
         a.add(Math.round(f * 100) / 100F);
      }
      return a;
   }

   private static JsonArray lines(List<String> v) {
      JsonArray a = new JsonArray();
      v.forEach(a::add);
      return a;
   }
}
