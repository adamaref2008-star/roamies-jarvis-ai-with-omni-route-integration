package dev.skyforge.ai.view;

import dev.skyforge.ai.care.Care;
import dev.skyforge.ai.motion.Hurt;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.phys.Vec3;

/** What damage does to the helmet's glass, the little picture of the suit, and the marks for shots on their way. */
final class Glass {
   /** How far the display slips just now, and which half has dropped out. */
   record Fit(float x, float y, boolean left, boolean right) {
      static final Fit STILL = new Fit(0, 0, false, false);
   }

   private Glass() {
   }

   private static float noise(int n) {
      n = (n << 13) ^ n;
      return ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7FFFFFFF) / 2147483647F;
   }

   /** Worse than half broken, the picture jumps in short bursts with calm between them. */
   static Fit fit(float wear, float time) {
      float bad = Mth.clamp((wear - 0.55F) / 0.45F, 0, 1);
      int beat = (int)(time / 2), spell = (int)(time / 26);
      if (bad <= 0 || noise(spell) > 0.12F + bad * 0.4F) {
         return Fit.STILL;
      }
      return new Fit((noise(beat) - 0.5F) * 9 * bad, (noise(beat + 77) - 0.5F) * 4 * bad, noise(beat + 5) < bad * 0.35F, noise(beat + 9) < bad * 0.35F);
   }

   /** The same cracks every time, more and longer as the helmet gives way, and bars of static in a bad spell. */
   static void cracks(GuiGraphics g, int w, int h, float wear, float time) {
      float k = Mth.clamp((wear - Care.SPARKS) / (1 - Care.SPARKS), 0, 1);
      if (k <= 0) {
         return;
      }
      float[][] hits = {{0.86F, 0.24F, 0}, {0.13F, 0.68F, 0.35F}, {0.72F, 0.9F, 0.65F}};
      for (int n = 0; n < hits.length; n++) {
         float in = Mth.clamp((k - hits[n][2]) / 0.35F, 0, 1);
         if (in <= 0) {
            continue;
         }
         float cx = hits[n][0] * w, cy = hits[n][1] * h;
         int rays = 9;
         for (int i = 0; i < rays; i++) {
            float a = (i + noise(n * 100 + i) * 0.8F) / rays * Mth.TWO_PI, x = cx, y = cy, reach = h * (0.1F + 0.2F * noise(n * 60 + i * 7)) * in;
            for (int j = 0; j < 4; j++) {
               a += (noise(n * 500 + i * 20 + j) - 0.5F) * 0.7F;
               float nx = x + Mth.cos(a) * reach / 4, ny = y + Mth.sin(a) * reach / 4, thin = 1 - j / 4F;
               Ink.line(g, x + 0.6F, y + 0.6F, nx + 0.6F, ny + 0.6F, 0.5F + thin * 0.5F, Ink.fade(0xA0000000, thin));
               Ink.line(g, x, y, nx, ny, 0.3F + thin * 0.6F, Ink.fade(0xD0EAF8FF, 0.25F + 0.75F * thin));
               if (j == 1) {                                                    // a chip between this ray and the next
                  float b = a + Mth.TWO_PI / rays;
                  Ink.line(g, nx, ny, cx + Mth.cos(b) * reach * 0.45F, cy + Mth.sin(b) * reach * 0.45F, 0.4F, 0x60EAF8FF);
               }
               x = nx;
               y = ny;
            }
         }
      }
      if (fit(wear, time) != Fit.STILL) {
         int beat = (int)(time / 2);
         for (int i = 0; i < 5; i++) {
            float y = noise(beat * 7 + i) * h, high = 1 + noise(beat + i * 3) * 5, x = noise(beat * 3 + i) * w * 0.7F, wide = w * (0.15F + 0.4F * noise(beat * 5 + i));
            int c = Ink.fade(i % 2 == 0 ? 0x60FFFFFF : 0x60102028, 0.4F + 0.6F * k);
            Ink.quad(g, x, y, c, x + wide, y, c & 0xFFFFFF, x + wide, y + high, c & 0xFFFFFF, x, y + high, c);
         }
      }
   }

   /** Head, body, legs and boots, each in the colour of how it is doing. */
   static void body(GuiGraphics g, LocalPlayer p, float x, float y, int white, int fine, int dim, int worn, int bad) {
      boolean beat = p.tickCount / 6 % 2 == 0;
      float sum = 0;
      int n = 0;
      float[][] boxes = {{9, 0, 15, 7}, {7, 8, 17, 22}, {2.5F, 8, 6, 21}, {18, 8, 21.5F, 21}, {7.5F, 23, 11.5F, 35}, {12.5F, 23, 16.5F, 35}, {7, 36, 11.5F, 40}, {12.5F, 36, 17, 40}};
      EquipmentSlot[] of = {EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.CHEST, EquipmentSlot.CHEST, EquipmentSlot.LEGS, EquipmentSlot.LEGS, EquipmentSlot.FEET, EquipmentSlot.FEET};
      for (int i = 0; i < boxes.length; i++) {
         float[] b = boxes[i];
         boolean on = SuitHelper.worn(p, of[i]) != null;
         float wear = Care.wear(p.getItemBySlot(of[i]));
         int c = !on ? Ink.fade(dim, 0.35F) : wear > Care.FAILING ? beat ? bad : Ink.fade(bad, 0.5F) : wear > Care.SPARKS ? worn : fine;
         int top = Ink.fade(c, on ? 0.75F : 0.5F), low = Ink.fade(c, on ? 0.35F : 0.2F);
         Ink.quad(g, x + b[0], y + b[1], top, x + b[2], y + b[1], top, x + b[2], y + b[3], low, x + b[0], y + b[3], low);
         Ink.line(g, x + b[0], y + b[1], x + b[2], y + b[1], 0.7F, c);
         if (on && (i < 2 || i == 4 || i == 6)) {
            sum += 1 - wear;
            n++;
         }
      }
      int whole = n == 0 ? 0 : Math.round(sum / n * 100);
      Ink.text(g, "SUIT", x + 32, y + 8, 0.55F, fine);
      Ink.text(g, whole + "%", x + 32, y + 14, 0.9F, whole < 25 ? bad : whole < 55 ? worn : white);
      Ink.text(g, "HEALTH", x + 32, y + 24, 0.55F, fine);
      Ink.text(g, String.valueOf(Mth.ceil(p.getHealth() + p.getAbsorptionAmount())), x + 32, y + 30, 0.9F, p.getHealth() <= 6 ? bad : white);
   }

   /** An arrow round the sight for every shot about to land, pointing at where it comes from. */
   static void incoming(GuiGraphics g, LocalPlayer p, float partial, int w, int h, int c) {
      if (Hurt.INCOMING.isEmpty()) {
         return;
      }
      float cx = w / 2F, cy = h / 2F;
      int n = 0;
      for (var q : Hurt.INCOMING) {
         if (!q.isAlive() || n++ == 6) {
            continue;
         }
         Vec3 from = q.getPosition(partial).subtract(p.getEyePosition(partial));
         float a = (float)(Math.atan2(from.z, from.x) - Math.toRadians(p.getViewYRot(partial) + 180)), near = (float)Mth.clamp(1 - from.length() / 40, 0.2, 1);
         float dx = Mth.cos(a), dy = Mth.sin(a), r = 34, s = 4 + 4 * near;
         Ink.quad(g, cx + dx * (r + s), cy + dy * (r + s), c, cx - dy * s * 0.8F + dx * (r - 2), cy + dx * s * 0.8F + dy * (r - 2), c, cx + dx * r, cy + dy * r, c, cx + dy * s * 0.8F + dx * (r - 2), cy - dx * s * 0.8F + dy * (r - 2), c);
         Ink.arc(g, cx, cy, r + s + 3, 1, a / Mth.TWO_PI - 0.03F, 0.06F, Ink.fade(c, near));
      }
      if (p.tickCount / 4 % 2 == 0) {
         Ink.centre(g, "INCOMING", cx, cy - 58, 0.9F, c);
      }
   }
}
