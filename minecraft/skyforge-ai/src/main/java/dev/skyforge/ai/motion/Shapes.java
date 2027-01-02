package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaternionf;

/** Drawings shared by the arm layer (seen from outside) and the first-person view. */
final class Shapes {
   private Shapes() {
   }

   /** Points +Y along {@code dir}. */
   static Quaternionf along(Vec3 dir) {
      return new Quaternionf().rotationTo(0, 1, 0, (float)dir.x, (float)dir.y, (float)dir.z);
   }

   /** A sweep of light between two angles, thin and faint at the tail. */
   private static void sweep(VertexConsumer vc, PoseStack pose, float radius, float width, float tail, float head, int rgb, float alpha) {
      int steps = Math.max(22, (int)(Math.abs(head - tail) * 9));
      float step = (head - tail) / steps;
      for (int i = 0; i < steps; i++) {
         float k = (i + 1F) / steps, w = width * k * (1.15F - 0.4F * k);
         float from = tail + i * step;
         float arc = Math.abs(step) / Mth.TWO_PI;
         float start = step < 0 ? from + step : from;
         slice(vc, pose, radius - w, radius, start, arc, rgb, alpha * k * k);
         slice(vc, pose, radius - w * 0.22F, radius + 0.02F, start, arc, 0xFFFFFF, alpha * k * k * k * 0.9F);
      }
   }

   private static void slice(VertexConsumer vc, PoseStack pose, float in, float out, float start, float arc, int rgb, float alpha) {
      var m = pose.last().pose();
      float a = start, b = start + arc * Mth.TWO_PI;                        // exactly edge to edge with the next one
      float[][] p = {{in, a}, {in, b}, {out, b}, {out, a}};
      int fade = (int)(Mth.clamp(alpha, 0, 1) * 255);
      for (int i = 0; i < 8; i++) {                                         // both faces
         float[] q = p[i < 4 ? i : 7 - i];
         vc.addVertex(m, Mth.cos(q[1]) * q[0], Mth.sin(q[1]) * q[0], 0).setColor(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, fade);
      }
   }

   /** The light a cut leaves behind, in model space: right is -x, up is -y, ahead is -z. */
   static void cut(VertexConsumer vc, PoseStack pose, int cut, float t, int rgb, float size) {
      if (cut == 4 || cut == 5 || cut == 6) {    // from the other side, or from both
         pose.pushPose();
         pose.scale(-1, 1, 1);
         cut(vc, pose, cut == 6 ? 1 : cut - 4, t, rgb, size);
         pose.popPose();
         if (cut < 6) {
            return;
         }
         cut = 1;
         size *= 1.1F;
      }
      float c = Motion.strike(t);
      if (t < 0.24F || t > 0.95F) {
         return;
      }
      float fade = Mth.clamp((0.95F - t) / 0.45F, 0, 1);
      if (cut == 3) {                            // a thrust: one long needle of light and rings it has gone through
         Vec3 from = new Vec3(-0.2, 0.1, -0.4), to = from.add(0.1, 0, -size * 1.5 * Math.max(0, c));
         Draw.beam(vc, pose, from, to, 0.09F * fade, rgb, 0.5F * fade);
         Draw.beam(vc, pose, from, to, 0.03F * fade, 0xFFFFFF, 0.95F * fade);
         for (int i = 1; i <= 3; i++) {
            Vec3 at = from.lerp(to, i / 3.2);
            pose.pushPose();
            pose.translate(at.x, at.y, at.z);
            float r = 0.12F + (1 - fade) * 0.3F * (4 - i) / 3;
            Draw.ring(vc, pose, r, r + 0.03F, 20, 0, 1, rgb, fade * 0.8F);
            pose.popPose();
         }
         return;
      }
      if (cut == 7) {                            // the shield's push: rings running out in front of it
         for (int i = 0; i < 3; i++) {
            float k = Mth.clamp((t - 0.28F - i * 0.08F) / 0.45F, 0, 1);
            if (k > 0 && k < 1) {
               pose.pushPose();
               pose.translate(0, 0, -0.7 - k * 1.3);
               float r = (0.35F + 0.55F * k) * size / 1.9F;
               Draw.ring(vc, pose, r, r + 0.07F * (1 - k) + 0.01F, 6, 0, 1, i == 1 ? 0xFFFFFF : rgb, (1 - k) * 0.9F);
               pose.popPose();
            }
         }
         return;
      }
      if (cut == 9) {
         cut = 2;
         size *= 1.2F;
      }
      pose.pushPose();
      float from, to, thin = 0.42F;
      switch (cut) {
         case 8 -> {                             // the whole circle, wide and low
            pose.mulPose(Axis.ZP.rotationDegrees(-5));
            pose.mulPose(Axis.XP.rotationDegrees(90));
            from = -5.6F;
            to = 1F;
            size *= 1.5F;
            thin = 0.16F;
         }
         case 0 -> {
            pose.mulPose(Axis.ZP.rotationDegrees(-10));
            pose.mulPose(Axis.XP.rotationDegrees(90));
            from = -3.5F;
            to = 0.35F;
         }
         case 1 -> {
            pose.mulPose(Axis.ZP.rotationDegrees(38));
            pose.mulPose(Axis.XP.rotationDegrees(90));
            from = 0.2F;
            to = -3.3F;
         }
         default -> {
            pose.mulPose(Axis.YP.rotationDegrees(90));
            pose.translate(0, 0, -0.2F);
            from = -2.1F;
            to = 1F;
         }
      }
      float head = Mth.lerp(c, from, to), tail = Mth.lerp(Math.max(0, c - 0.75F * fade), from, to);
      sweep(vc, pose, size, size * thin, tail, head, rgb, 0.85F * fade);
      pose.popPose();
   }

   /** Light running down an edge between two points. */
   static void edge(VertexConsumer vc, PoseStack pose, Vec3 root, Vec3 tip, float time, int rgb, float alpha) {
      Draw.beam(vc, pose, root, tip, 0.035F, rgb, alpha * 0.35F);
      Draw.beam(vc, pose, root, tip, 0.012F, 0xFFFFFF, alpha * 0.8F);
      for (int i = 0; i < 2; i++) {
         Vec3 at = root.lerp(tip, (time * 0.07F + i * 0.5F) % 1);
         pose.pushPose();
         pose.translate(at.x, at.y, at.z);
         Draw.orb(vc, pose, 0.055F, rgb, alpha * 0.7F);
         pose.popPose();
      }
   }
}
