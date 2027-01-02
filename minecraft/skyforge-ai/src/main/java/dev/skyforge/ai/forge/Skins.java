package dev.skyforge.ai.forge;

import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.logging.LogUtils;
import dev.skyforge.suit.Suit;
import java.io.InputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlot;

/** Paints a designed suit: takes the stock texture its body was drawn with and swaps every material for the new colours. */
public final class Skins {
   private static final Pattern OURS = Pattern.compile("forge(\\d\\d)(.*)");
   private static final Map<String, Blueprint> PAINTED = new HashMap<>();
   private static final Map<String, boolean[]> SHINING = new HashMap<>();
   private static final int SIZE = 512;
   /** Which piece is about to be drawn: pieces of one suit can come from different stock bodies. */
   public static EquipmentSlot slot = EquipmentSlot.CHEST;

   private Skins() {
   }

   /** Where a suit texture lives; null means it is not one of ours. */
   public static ResourceLocation file(String name) {
      Matcher m = OURS.matcher(name);
      if (!m.matches()) {
         return null;
      }
      Suit suit = Forge.suit(Integer.parseInt(m.group(1)) - 1);
      Blueprint b = Forge.of(suit);
      String base = (b == null ? Suit.VANGUARD : b.from(slot)).id, end = m.group(2);
      if (end.matches("_stealth|_arctic|_ember|_steel")) {
         end = "";
      }
      if (b == null || !end.matches("(_reveal\\d)?(_glow)?")) {
         return stock((b == null || b.art.isEmpty() ? base : b.art) + end);
      }
      if (!b.art.isEmpty()) {
         return stock(b.art + end);
      }
      if (end.startsWith("_reveal") && !b.from(slot).nano()) {
         end = end.endsWith("_glow") ? "_glow" : "";     // only nano bodies have pictures of themselves growing
      }
      ResourceLocation at = ResourceLocation.fromNamespaceAndPath("skyforge", "forged/" + m.group(1) + "_" + (b.shape != null ? "own" : base) + end);
      if (PAINTED.get(at.getPath()) != b) {
         try {
            Minecraft.getInstance().getTextureManager().register(at, new DynamicTexture(b.shape != null ? fresh(b, end.endsWith("_glow"), suit.id) : paint(b, base, end)));
         } catch (Exception e) {
            LogUtils.getLogger().warn("[Skyforge] could not paint {}", b.name, e);
            return stock(base + end);
         }
         PAINTED.put(at.getPath(), b);
      }
      return at;
   }

   /** For a design that isn't in the world yet. */
   static ResourceLocation trial(Blueprint b, Suit from, boolean light) {
      if (!b.art.isEmpty()) {
         return stock(b.art + (light ? "_glow" : ""));
      }
      ResourceLocation at = ResourceLocation.fromNamespaceAndPath("skyforge", "forged/trial_" + from.id + (light ? "_glow" : ""));
      if (PAINTED.get(at.getPath()) != b) {
         try {
            Minecraft.getInstance().getTextureManager().register(at, new DynamicTexture(paint(b, from.id, light ? "_glow" : "")));
         } catch (Exception e) {
            return stock(from.id + (light ? "_glow" : ""));
         }
         PAINTED.put(at.getPath(), b);
      }
      return at;
   }


   private static ResourceLocation stock(String name) {
      return ResourceLocation.fromNamespaceAndPath("skyforge", "textures/suit/" + name + ".png");
   }

   private static NativeImage read(String name) throws Exception {
      try (InputStream in = Minecraft.getInstance().getResourceManager().open(stock(name))) {
         return NativeImage.read(in);
      }
   }

   /** Which spots of a made-from-nothing suit shine, for the model builder. */
   static dev.skyforge.client.HardSurface.Lights lit(String id) {
      boolean[] on = SHINING.get(id);
      return on == null ? null : (u0, v0, u1, v1) -> {
         for (int y = Math.max(0, (int)(v0 * SIZE)); y < Math.min(SIZE, Math.ceil(v1 * SIZE)); y++) {
            for (int x = Math.max(0, (int)(u0 * SIZE)); x < Math.min(SIZE, Math.ceil(u1 * SIZE)); x++) {
               if (on[y * SIZE + x]) {
                  return true;
               }
            }
         }
         return false;
      };
   }

   /** The whole sheet for a made-from-nothing suit: plain shells, the small paintings, and a swatch of every paint. */
   private static NativeImage fresh(Blueprint b, boolean light, String id) throws Exception {
      Shape s = b.shape;
      NativeImage out = new NativeImage(SIZE, SIZE, true);
      boolean[] on = new boolean[SIZE * SIZE];
      // where each shell sits on the sheet: corner, then width, height and depth of its box
      Object[][] shells = {{"head", 0, 0, 8, 8, 8}, {"body", 32, 0, 8, 12, 4}, {"arms", 56, 0, 4, 12, 4}, {"legs", 72, 0, 4, 12, 4},
         {"boots", 88, 0, 4, 6, 4}, {"waist", 104, 0, 8, 3, 4}, {"head", 0, 16, 8, 7, 1}};
      try (NativeImage metal = read("vanguard")) {
         int k = SIZE / 128, m = metal.getWidth() / 128;
         float[] mean = average(metal, 0, 32 * m, 32 * m, 16 * m);
         for (int y = 0; y < SIZE; y++) {
            for (int x = 0; x < SIZE; x++) {
               float gx = (x + 0.5F) / k, gy = (y + 0.5F) / k;
               char paint = '.';
               float shade = 1;
               if (gy >= 32 && gy < 48) {
                  paint = "psad".charAt(Math.min(3, (int)gx / 32));
               } else if (gy >= 48 && gy < 64) {
                  paint = "g123".charAt(Math.min(3, (int)gx / 32));
               } else {
                  for (Object[] a : shells) {
                     int u = (int)a[1], v = (int)a[2], w = (int)a[3], h = (int)a[4], d = (int)a[5];
                     if (gx < u || gx >= u + 2 * (w + d) || gy < v || gy >= v + d + h || (int)a[2] == 0 && a[0].equals("head") && gy >= 16) {
                        continue;
                     }
                     char art = art(s, (String)a[0], v == 16, gx - u, gy - v, w, h, d);
                     if (art != '.') {
                        paint = art;             // the picture has its own light and shade
                        break;
                     }
                     paint = s.shell((String)a[0]);
                     float fx = (gx - u - d) / w, bx = (gx - u - 2 * d - w) / w, fy = (gy - v - d) / h;
                     if (fy >= 0) {
                        shade = 1.06F - 0.2F * fy;
                        float seam = Math.abs(fy * h % 4 - 2);
                        shade *= !a[0].equals("head") && seam < 0.14F ? 0.55F : 1;
                     }
                     char over = '.';
                     if (v == 16 && fx >= 0 && fx < 1 && fy >= 0) {
                        over = Shape.at(s.face, fx, fy);
                     } else if (a[0].equals("body") && fy >= 0) {
                        over = fx >= 0 && fx < 1 ? Shape.at(s.chest, fx, fy) : bx >= 0 && bx < 1 ? Shape.at(s.back, bx, fy) : '.';
                     }
                     paint = over == '.' ? paint : over;
                     break;
                  }
               }
               if (paint == '.') {
                  continue;
               }
               on[y * SIZE + x] = paint == 'g';
               if (light && paint != 'g') {
                  continue;
               }
               int c = metal.getPixelRGBA(Math.floorMod(x * m / k, 32 * m), 32 * m + Math.floorMod(y * m / k, 16 * m));
               float grain = shade(mean, c & 255, c >> 8 & 255, c >> 16 & 255);
               grain = s.square ? 1 + (grain - 1) * 0.35F : grain;
               int want = switch (paint) {
                  case 's' -> b.secondary;
                  case 'a' -> b.accent;
                  case 'd' -> b.dark;
                  case 'g' -> b.glow;
                  case '1' -> b.more[0];
                  case '2' -> b.more[1];
                  case '3' -> b.more[2];
                  default -> pattern(b, gx, gy);
               };
               if (!s.kit.isEmpty() && gy >= 32 && gy < 48) {          // plates made of small tiles, lit from above, dark in the grooves
                  int tile = 2 * k, tx = x % tile, ty = y % tile;
                  grain *= (0.88F + 0.22F * ((x / tile * 7 + y / tile * 13) % 5) / 4) * (tx == tile - 1 || ty == tile - 1 ? 0.7F : tx == 0 || ty == 0 ? 1.18F : 1);
               }
               out.setPixelRGBA(x, y, 0xFF000000 | lit(want, paint == 'g' ? 1.15F : shade * grain));
            }
         }
      }
      SHINING.put(id, on);
      return out;
   }

   /** What a suit read from a picture has at this spot of a box's unfolded sides, or '.'. */
   private static char art(Shape s, String shell, boolean visor, float x, float y, int w, int h, int d) {
      String part = switch (shell) {
         case "arms" -> "arm";
         case "legs", "boots" -> "leg";
         case "waist" -> "body";
         default -> shell;
      };
      if (!s.skin.containsKey(part + "_front")) {
         return '.';
      }
      float from = visor ? 0.1F : shell.equals("boots") ? 0.5F : shell.equals("waist") ? 0.75F : 0, to = visor ? 0.975F : 1;
      if (y < d) {                                 // the lid and the underside carry on from the front's edge
         return Shape.at(s.skin.get(part + "_front"), x < d + w ? (x - d) / w : (x - d - w) / w, x < d + w ? from : 0.999F);
      }
      float v = from + (to - from) * (y - d) / h;
      if (x >= d && x < d + w) {
         return Shape.at(s.skin.get(part + "_front"), (x - d) / w, v);
      }
      boolean behind = x >= 2 * d + w;
      List<String> grid = s.skin.getOrDefault(part + (behind ? "_back" : "_side"), List.of());
      return Shape.at(grid, behind ? (x - 2 * d - w) / w : visor ? 0 : x < d ? 1 - x / d : (x - d - w) / d, v);
   }

   private static NativeImage paint(Blueprint b, String base, String end) throws Exception {
      float[][] from = new float[5][];
      try (NativeImage main = read(base)) {
         int u = main.getWidth() / 128;            // the sheet is laid out on a 128 grid with a swatch of each material
         for (int i = 0; i < 4; i++) {
            from[i] = average(main, i * 32 * u, 32 * u, 32 * u, 16 * u);
         }
         from[4] = average(main, 0, 48 * u, 32 * u, 16 * u);
      }
      int[] to = {b.primary, b.secondary, b.accent, b.dark, b.glow};
      boolean light = end.endsWith("_glow");
      NativeImage img = read(base + end);
      int u = Math.max(1, img.getWidth() / 128);
      for (int y = 0; y < img.getHeight(); y++) {
         for (int x = 0; x < img.getWidth(); x++) {
            int c = img.getPixelRGBA(x, y);
            if (c >>> 24 == 0) {
               continue;
            }
            float r = c & 255, g = c >> 8 & 255, bl = c >> 16 & 255;
            int gx = x / u, gy = y / u, pick;
            if (light) {
               pick = 4;
            } else if (gy >= 32 && gy < 48) {
               pick = Math.min(3, gx / 32);
            } else if (gy >= 48 && gx < 32) {
               pick = 4;
            } else {
               pick = nearest(from, r, g, bl);
            }
            float shade = shade(from[pick], r, g, bl);
            int want = to[pick];
            if (pick == 0) {
               want = pattern(b, x * 128F / img.getWidth(), y * 128F / img.getHeight());
            }
            img.setPixelRGBA(x, y, c & 0xFF000000 | lit(want, shade));
         }
      }
      return img;
   }

   private static float[] average(NativeImage img, int x0, int y0, int w, int h) {
      float[] sum = {0, 0, 0};
      int n = 0;
      for (int y = y0; y < y0 + h; y += 3) {
         for (int x = x0; x < x0 + w; x += 3) {
            int c = img.getPixelRGBA(x, y);
            if (c >>> 24 != 0) {
               sum[0] += c & 255;
               sum[1] += c >> 8 & 255;
               sum[2] += c >> 16 & 255;
               n++;
            }
         }
      }
      for (int i = 0; i < 3; i++) {
         sum[i] = n == 0 ? 128 : sum[i] / n;
      }
      return sum;
   }

   private static float shade(float[] s, float r, float g, float b) {
      float k = (r * s[0] + g * s[1] + b * s[2]) / Math.max(60, s[0] * s[0] + s[1] * s[1] + s[2] * s[2]);
      return Math.max(0.25F, Math.min(2, k));
   }

   private static int nearest(float[][] all, float r, float g, float b) {
      int best = 0;
      float least = Float.MAX_VALUE;
      for (int i = 0; i < all.length; i++) {
         float[] s = all[i];
         float k = shade(s, r, g, b), dr = r - k * s[0], dg = g - k * s[1], db = b - k * s[2];
         float off = dr * dr + dg * dg + db * db + 900 * Math.abs((float)Math.log(k));
         if (off < least) {
            least = off;
            best = i;
         }
      }
      return best;
   }

   /** Colour times light, with bright spots running to white the way metal does. Returned in the image's own order. */
   private static int lit(int rgb, float k) {
      float over = Math.max(0, k - 1) * 0.45F, down = Math.min(1, k);
      int r = part(rgb >> 16 & 255, down, over), g = part(rgb >> 8 & 255, down, over), b = part(rgb & 255, down, over);
      return b << 16 | g << 8 | r;
   }

   private static int part(int v, float down, float over) {
      float f = v * down;
      return Math.max(0, Math.min(255, Math.round(f + (255 - f) * over)));
   }

   private static int pattern(Blueprint b, float x, float y) {
      int p = b.primary, s = b.secondary, d = b.dark;
      return switch (b.pattern) {
         case "stripes" -> Math.floorMod((int)((x + y) * 1.0F), 6) < 2 ? s : p;
         case "panels" -> Math.floorMod((int)x / 4 + (int)y / 4, 2) == 0 ? p : mix(p, d, 0.35F);
         case "camo" -> {
            double n = Math.sin(x * 0.9 + Math.sin(y * 0.7) * 2) + Math.sin(y * 1.1 + Math.sin(x * 0.5) * 2.4);
            yield n > 0.7 ? mix(p, s, 0.6F) : n < -0.7 ? mix(p, d, 0.6F) : p;
         }
         case "circuit" -> {
            boolean line = Math.floorMod((int)(y * 2), 9) == 0 && Math.floorMod((int)x / 5, 3) != 0 || Math.floorMod((int)(x * 2), 13) == 0 && Math.floorMod((int)y / 4, 2) == 0;
            yield line ? mix(p, b.glow, 0.75F) : p;
         }
         case "scales" -> {
            float cy = y % 3 / 3, cx = ((x + ((int)(y / 3) % 2 == 0 ? 0 : 1.5F)) % 3) / 3 - 0.5F;
            yield mix(p, d, cx * cx * 4 + cy > 1 ? 0.5F : 0);
         }
         case "steel" -> {                       // brushed metal that has seen use: fine lines, quiet panels, a scratch here and there
            int line = (int)(y * 4), cell = (int)(x * 2) * 7919 ^ (int)(y * 2) * 104729, mark = (cell * 31 ^ cell >>> 7) & 255;
            float k = ((line * 73 ^ line >> 3) & 7) / 7F * 0.1F + Math.floorMod((int)x / 7 + (int)y / 5, 3) * 0.04F;
            yield mark < 5 ? mix(p, 0xB4B8BE, 0.3F) : mix(p, d, k);
         }
         case "fade" -> mix(p, s, Math.max(0, Math.min(1, (y % 16) / 16)));
         default -> p;
      };
   }

   static int mix(int a, int b, float t) {
      int r = Math.round((a >> 16 & 255) * (1 - t) + (b >> 16 & 255) * t);
      int g = Math.round((a >> 8 & 255) * (1 - t) + (b >> 8 & 255) * t);
      int l = Math.round((a & 255) * (1 - t) + (b & 255) * t);
      return r << 16 | g << 8 | l;
   }
}
