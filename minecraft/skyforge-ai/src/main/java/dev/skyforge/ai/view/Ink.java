package dev.skyforge.ai.view;

import com.mojang.blaze3d.vertex.VertexConsumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.util.Mth;
import org.joml.Matrix4f;

/** Smooth lines, arcs and glass for flat screens. Angles are in turns, clockwise from three o'clock; colours are ARGB. */
public final class Ink {
   private Ink() {
   }

   private static void v(VertexConsumer vc, Matrix4f m, float x, float y, int argb) {
      vc.addVertex(m, x, y, 0).setColor(argb);
   }

   /** Four corners in any order round the shape: drawn from both sides, so none is lost. */
   public static void quad(GuiGraphics g, float x1, float y1, int c1, float x2, float y2, int c2, float x3, float y3, int c3, float x4, float y4, int c4) {
      VertexConsumer vc = g.bufferSource().getBuffer(RenderType.gui());
      Matrix4f m = g.pose().last().pose();
      if ((x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1) + (x3 - x1) * (y4 - y1) - (y3 - y1) * (x4 - x1) < 0) {
         v(vc, m, x1, y1, c1);
         v(vc, m, x2, y2, c2);
         v(vc, m, x3, y3, c3);
         v(vc, m, x4, y4, c4);
      } else {
         v(vc, m, x4, y4, c4);
         v(vc, m, x3, y3, c3);
         v(vc, m, x2, y2, c2);
         v(vc, m, x1, y1, c1);
      }
   }

   public static int fade(int argb, float k) {
      return (int)((argb >>> 24) * Mth.clamp(k, 0, 1)) << 24 | argb & 0xFFFFFF;
   }

   /** A band between two radii; the colour can change along it. */
   public static void band(GuiGraphics g, float cx, float cy, float r1, float r2, float start, float sweep, int inner, int outer, float fadeStart, float fadeEnd) {
      int n = Math.max(2, (int)(Math.abs(sweep) * Math.min(150, 18 + r2 * 1.1F)));
      float px1 = 0, py1 = 0, px2 = 0, py2 = 0, pk = 0;
      for (int i = 0; i <= n; i++) {
         float t = i / (float)n, a = (start + sweep * t) * Mth.TWO_PI, c = (float)Math.cos(a), s = (float)Math.sin(a), k = Mth.lerp(t, fadeStart, fadeEnd);
         float x1 = cx + c * r1, y1 = cy + s * r1, x2 = cx + c * r2, y2 = cy + s * r2;
         if (i > 0) {
            quad(g, px1, py1, fade(inner, pk), px2, py2, fade(outer, pk), x2, y2, fade(outer, k), x1, y1, fade(inner, k));
         }
         px1 = x1;
         py1 = y1;
         px2 = x2;
         py2 = y2;
         pk = k;
      }
   }

   public static void arc(GuiGraphics g, float cx, float cy, float r, float thick, float start, float sweep, int argb) {
      band(g, cx, cy, r - thick / 2, r + thick / 2, start, sweep, argb, argb, 1, 1);
   }

   /** An arc with light bleeding off both edges. */
   public static void glow(GuiGraphics g, float cx, float cy, float r, float thick, float start, float sweep, int argb, float spread) {
      int soft = fade(argb, 0.42F), none = argb & 0xFFFFFF;
      band(g, cx, cy, r - thick / 2 - spread, r - thick / 2, start, sweep, none, soft, 1, 1);
      band(g, cx, cy, r + thick / 2, r + thick / 2 + spread, start, sweep, soft, none, 1, 1);
      arc(g, cx, cy, r, thick, start, sweep, argb);
   }

   /** Little ticks round a circle. */
   public static void ticks(GuiGraphics g, float cx, float cy, float r, float length, float start, float sweep, int count, int argb, float thick) {
      for (int i = 0; i <= count; i++) {
         float a = (start + sweep * i / count) * Mth.TWO_PI, c = (float)Math.cos(a), s = (float)Math.sin(a);
         line(g, cx + c * r, cy + s * r, cx + c * (r + length), cy + s * (r + length), thick, argb);
      }
   }

   public static void line(GuiGraphics g, float x1, float y1, float x2, float y2, float thick, int argb) {
      float dx = x2 - x1, dy = y2 - y1, l = Math.max(1e-3F, (float)Math.hypot(dx, dy)), nx = -dy / l * thick / 2, ny = dx / l * thick / 2;
      quad(g, x1 + nx, y1 + ny, argb, x2 + nx, y2 + ny, argb, x2 - nx, y2 - ny, argb, x1 - nx, y1 - ny, argb);
   }

   public static void text(GuiGraphics g, String s, float x, float y, float size, int argb) {
      g.pose().pushPose();
      g.pose().translate(x, y, 0);
      g.pose().scale(size, size, 1);
      g.drawString(Minecraft.getInstance().font, s, 0, 0, argb, false);
      g.pose().popPose();
   }

   public static float width(String s, float size) {
      return Minecraft.getInstance().font.width(s) * size;
   }

   public static void right(GuiGraphics g, String s, float x, float y, float size, int argb) {
      text(g, s, x - width(s, size), y, size, argb);
   }

   public static void centre(GuiGraphics g, String s, float x, float y, float size, int argb) {
      text(g, s, x - width(s, size) / 2, y, size, argb);
   }
}
