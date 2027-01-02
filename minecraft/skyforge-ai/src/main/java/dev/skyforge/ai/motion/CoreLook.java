package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.CoreSpec;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;

/**
 * Cores with a shape: a metal frame in the outline of a circle, triangle, hexagon, diamond, star or square, and a pattern of light inside it.
 * Everything lies in the plane of the chest, y up, and looks the same from a screen as on a suit.
 */
public final class CoreLook {
   private static final int ROUND = 28;

   private CoreLook() {
   }

   /** The outline, once round, for a radius of 1. */
   private static Vec3[] outline(String shape) {
      int n = switch (shape) {
         case "triangle" -> 3;
         case "hexagon" -> 6;
         case "diamond", "square" -> 4;
         case "star" -> 10;
         default -> ROUND;
      };
      Vec3[] out = new Vec3[n];
      for (int i = 0; i < n; i++) {
         double a = i * Math.PI * 2 / n + (shape.equals("triangle") ? -Math.PI / 2 : shape.equals("square") ? Math.PI / 4 : Math.PI / 2), r = shape.equals("star") && i % 2 == 1 ? 0.52 : shape.equals("triangle") ? 1.18 : 1;
         out[i] = new Vec3(Math.cos(a) * r * (shape.equals("diamond") ? 0.74 : 1), Math.sin(a) * r, 0);
      }
      return out;
   }

   private static Vec3 on(Vec3[] o, double t) {
      double at = (t - Math.floor(t)) * o.length;
      int i = (int)at % o.length;
      return o[i].lerp(o[(i + 1) % o.length], at - Math.floor(at));
   }

   private static void line(VertexConsumer vc, PoseStack pose, Vec3[] o, float r, float wide, int rgb, float alpha) {
      for (int i = 0; i < o.length; i++) {
         Vec3 a = o[i].scale(r), b = o[(i + 1) % o.length].scale(r), on = b.subtract(a).normalize().scale(wide * 0.3);
         bar(vc, pose, a.subtract(on), b.add(on), wide, rgb, alpha);
      }
   }

   /** The metal: bars along the outline with a bright inner lip, and a dark plate behind the light. Sizes in blocks. */
   public static void frame(PoseStack pose, MultiBufferSource buffers, int light, CoreSpec c, float size, int metal) {
      Mech m = new Mech(pose, buffers, light, false);
      Vec3[] o = outline(c.shape);
      float w = size * 16 * 0.17F, r = size * 1.13F;
      for (int i = 0; i < o.length; i++) {
         Vec3 a = o[i].scale(r), b = o[(i + 1) % o.length].scale(r);
         float l = m.stand(a.toVector3f(), b.toVector3f(), new org.joml.Vector3f(0, 0, 1));
         m.box(-w, -w * 0.45F, -w * 1.1F, w, l + w * 0.45F, w * 1.1F, 1, o.length == ROUND && i % 7 == 0 ? Mech.shade(metal, 0.55F) : metal);
         m.pop();
      }
      if (o.length != ROUND && !c.shape.equals("star")) {       // bolts on the corners
         for (Vec3 v : o) {
            float x = (float)v.x * r * 16, y = (float)v.y * r * 16;
            m.box(x - w * 1.25F, y - w * 1.25F, -w * 1.5F, x + w * 1.25F, y + w * 1.25F, w * 1.2F, 0.75F, Mech.DARK);
         }
      }
      // the back: bars from side to side, dark, filling the outline
      float step = size * 16 / 5;
      for (float y = -size * 16 * 1.1F; y < size * 16 * 1.1F; y += step) {
         float mid = (y + step / 2) / 16 / size, lo = 9, hi = -9;
         for (int i = 0; i < o.length; i++) {
            Vec3 a = o[i], b = o[(i + 1) % o.length];
            if (a.y > mid != b.y > mid) {
               float x = (float)(a.x + (b.x - a.x) * (mid - a.y) / (b.y - a.y));
               lo = Math.min(lo, x);
               hi = Math.max(hi, x);
            }
         }
         if (hi > lo) {
            m.box(lo * size * 16, y, -w, hi * size * 16, y + step, -w * 0.5F, 1, 0xFF161A22);
         }
      }
   }

   /** The light. {@code live} 0 to 1.2 is how awake it is. */
   public static void light(PoseStack pose, VertexConsumer vc, CoreSpec c, float size, float time, float live) {
      Vec3[] o = outline(c.shape);
      int rgb = c.colour, pale = Jets.mix(rgb, 0xFFFFFF, 0.55F);
      float beat = 0.9F + 0.1F * Mth.sin(time * 0.16F), a = live * beat;
      line(vc, pose, o, size, size * 0.34F, rgb, a);
      line(vc, pose, o, size, size * 0.12F, 0xFFFFFF, a);
      switch (c.design) {
         case "rings" -> {                          // the same outline again and again, light running inwards
            for (int i = 0; i < 4; i++) {
               float k = 1 - Mth.frac(time * 0.012F + i / 4F);
               line(vc, pose, o, size * (0.12F + 0.8F * k), size * 0.14F, i % 2 == 0 ? rgb : pale, a * Mth.sin(k * Mth.PI));
            }
            hub(vc, pose, size * 0.2F, rgb, a);
         }
         case "spokes" -> {                         // out to every corner, a spark on each
            int n = o.length == ROUND ? 8 : o.length;
            for (int i = 0; i < n; i++) {
               Vec3 end = on(o, i / (double)n).scale(size * 0.94F), from = end.scale(0.3);
               bar(vc, pose, from, end, 2.2F * size * 0.1F, rgb, a * 0.75F);
               bar(vc, pose, from, end, 2.2F * size * 0.035F, 0xFFFFFF, a * 0.8F);
               float t = Mth.frac(time * 0.03F + i * 0.37F);
               dot(vc, pose, from.lerp(end, t), size * 0.09F, 0xFFFFFF, a * Mth.sin(t * Mth.PI));
            }
            line(vc, pose, o, size * 0.55F, size * 0.12F, pale, a * 0.7F);
            hub(vc, pose, size * 0.26F, rgb, a);
         }
         case "coils" -> {                          // wound bars all the way round, lit one after another
            int n = o.length == ROUND ? 10 : o.length == 3 ? 9 : 12;
            for (int i = 0; i < n; i++) {
               Vec3 at = on(o, (i + 0.5) / n);
               float lit = 0.45F + 0.55F * Math.max(0, Mth.cos((i / (float)n - Mth.frac(time * 0.01F)) * Mth.TWO_PI));
               bar(vc, pose, at.scale(size * 0.58), at.scale(size * 0.86), size * (o.length == ROUND ? 0.24F : 0.2F), rgb, a * lit);
               bar(vc, pose, at.scale(size * 0.62), at.scale(size * 0.82), 2.2F * size * 0.07F, 0xFFFFFF, a * lit);
            }
            line(vc, pose, o, size * 0.46F, size * 0.14F, rgb, a * 0.9F);
            hub(vc, pose, size * 0.24F, rgb, a);
         }
         case "vortex" -> {                         // arms of light pouring into the middle
            for (int arm = 0; arm < 3; arm++) {
               Vec3 last = null;
               for (int i = 0; i <= 14; i++) {
                  float k = i / 14F;
                  Vec3 at = on(o, arm / 3.0 + k * 0.55 + time * 0.006).scale(size * (0.94F - 0.84F * k));
                  if (last != null) {
                     bar(vc, pose, last, at, 2.2F * size * (0.05F + 0.1F * k), Jets.mix(rgb, 0xFFFFFF, k * k), a * (0.35F + 0.65F * k));
                  }
                  last = at;
               }
            }
            hub(vc, pose, size * 0.2F, rgb, a);
         }
         case "orbits" -> {                         // rings inside one another, turning against each other, with a mark of light for every suit
            for (int ring = 0; ring < 3; ring++) {
               int n = 12 - ring * 3, way = ring % 2 == 0 ? 1 : -1;
               for (int i = 0; i < n; i++) {
                  double t = i / (double)n + way * time * (0.0035 + 0.002 * ring);
                  float r = size * (0.84F - 0.2F * ring);
                  bar(vc, pose, on(o, t).scale(r), on(o, t + 0.62 / n).scale(r), size * 0.19F, ring == 1 ? pale : rgb, a * (i % 3 == 0 ? 1 : 0.6F));
               }
            }
            hub(vc, pose, size * (0.27F + 0.03F * Mth.sin(time * 0.11F)), rgb, a);
         }
         case "web" -> {                            // a lattice: every point tied to the ones across from it
            int n = o.length == ROUND ? 8 : o.length == 3 ? 6 : o.length == 4 ? 8 : o.length;
            for (int i = 0; i < n; i++) {
               float shimmer = 0.5F + 0.5F * Mth.sin(time * 0.09F + i * 1.7F);
               bar(vc, pose, on(o, i / (double)n).scale(size * 0.92F), on(o, (i + n / 2 - (n > 6 ? 1 : 0)) / (double)n).scale(size * 0.92F), 2.2F * size * 0.05F, i % 2 == 0 ? rgb : pale, a * (0.35F + 0.55F * shimmer));
            }
            hub(vc, pose, size * 0.16F, rgb, a);
         }
         default -> {                               // one clear stone of light in the middle
            line(vc, pose, o, size * 0.66F, size * 0.12F, pale, a * 0.65F);
            line(vc, pose, o, size * 0.36F, size * 0.48F, rgb, a * 0.8F);
            hub(vc, pose, size * 0.34F, rgb, a);
         }
      }
   }

   /** A flat strip of light in the plane of the core, soft at both edges. */
   private static void bar(VertexConsumer vc, PoseStack pose, Vec3 a, Vec3 b, float wide, int rgb, float alpha) {
      Vec3 on = b.subtract(a);
      double l = on.length();
      if (l < 1.0E-5) {
         return;
      }
      float x = (float)(-on.y / l * wide * 0.5), y = (float)(on.x / l * wide * 0.5);
      var m = pose.last().pose();
      float[][] at = {{(float)a.x, (float)a.y}, {(float)b.x, (float)b.y}};
      alpha = Math.min(1, alpha);
      for (int s = -1; s <= 1; s += 2) {          // full in the middle, nothing at the edge
         vertex(vc, m, at[0][0], at[0][1], rgb, alpha);
         vertex(vc, m, at[0][0] + x * s, at[0][1] + y * s, rgb, 0);
         vertex(vc, m, at[1][0] + x * s, at[1][1] + y * s, rgb, 0);
         vertex(vc, m, at[1][0], at[1][1], rgb, alpha);
      }
   }

   private static void vertex(VertexConsumer vc, org.joml.Matrix4f m, float x, float y, int rgb, float alpha) {
      vc.addVertex(m, x, y, 0).setColor(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, (int)(alpha * 255));
   }

   private static void hub(VertexConsumer vc, PoseStack pose, float r, int rgb, float alpha) {
      disc(vc, pose, r * 1.7F, rgb, alpha);
      disc(vc, pose, r * 0.9F, 0xFFFFFF, alpha);
   }

   private static void disc(VertexConsumer vc, PoseStack pose, float r, int rgb, float alpha) {
      var m = pose.last().pose();
      for (int i = 0; i < 16; i++) {
         float a = i * Mth.TWO_PI / 16, b = (i + 1) * Mth.TWO_PI / 16;
         vertex(vc, m, 0, 0, rgb, Math.min(1, alpha));
         vertex(vc, m, 0, 0, rgb, Math.min(1, alpha));
         vertex(vc, m, Mth.cos(a) * r, Mth.sin(a) * r, rgb, 0);
         vertex(vc, m, Mth.cos(b) * r, Mth.sin(b) * r, rgb, 0);
      }
   }

   private static void dot(VertexConsumer vc, PoseStack pose, Vec3 at, float r, int rgb, float alpha) {
      pose.pushPose();
      pose.translate(at.x, at.y, at.z);
      disc(vc, pose, r, rgb, alpha);
      pose.popPose();
   }
}
