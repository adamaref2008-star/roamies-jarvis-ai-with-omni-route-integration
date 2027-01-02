package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import net.minecraft.client.Minecraft;
import net.minecraft.util.Mth;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** What every blaster shares: a bolt shaped like a comet, the shock it pushes ahead of it, and the glowing scar it leaves where it lands. */
final class Strike {
   private static final int MOST = 48;

   private static final class Scar {
      Vec3 at, out;
      int rgb, age, life;
      float size;
      long seed;
   }

   private static final List<Scar> SCARS = new ArrayList<>();

   private Strike() {
   }

   static void clear() {
      SCARS.clear();
   }

   static void tick() {
      SCARS.removeIf(s -> ++s.age > s.life);
   }

   /** A flame in a colour somebody picked, as against the three the mod always had. */
   static boolean own(int[] ramp) {
      return ramp.length == 4 && ramp != Draw.BASE;
   }

   static int mix(int a, int b, float k) {
      return (int)Mth.lerp(k, a >> 16 & 255, b >> 16 & 255) << 16 | (int)Mth.lerp(k, a >> 8 & 255, b >> 8 & 255) << 8 | (int)Mth.lerp(k, a & 255, b & 255);
   }

   /** Thin and faint at the tail, broad and white at the front, with a pointed nose. */
   static void comet(VertexConsumer vc, PoseStack pose, Vec3 tail, Vec3 head, float w, int rgb, float alpha) {
      Vec3 path = head.subtract(tail);
      double length = path.length();
      if (length < 0.05 || alpha <= 0.01F) {
         return;
      }
      Vec3 dir = path.scale(1 / length), nose = head.add(dir.scale(w * 5));
      int n = 7;
      for (int i = 0; i < n; i++) {
         float k = (i + 1) / (float)n;
         Vec3 a = tail.add(path.scale(i / (double)n)), c = tail.add(path.scale((i + 1) / (double)n));
         Draw.beam(vc, pose, a, c, w * (0.2F + 0.8F * k * k), rgb, alpha * k * 0.75F);
         if (i > 1) {
            Draw.beam(vc, pose, a, c, w * 0.42F * k, mix(rgb, 0xFFFFFF, k), alpha * k);
         }
      }
      Draw.beam(vc, pose, head, head.add(dir.scale(w * 2)), w * 0.72F, rgb, alpha * 0.8F);
      Draw.beam(vc, pose, head, nose, w * 0.34F, 0xFFFFFF, alpha);
   }

   /** The shock a fast bolt pushes before it: swept-back blades that turn with it. */
   static void cone(VertexConsumer vc, PoseStack pose, Vec3 head, Vec3 dir, Vec3 side, Vec3 up, float size, float turn, int blades, int rgb, float alpha) {
      for (int i = 0; i < blades; i++) {
         double a = turn + i * Math.PI * 2 / blades;
         Vec3 out = side.scale(Math.cos(a)).add(up.scale(Math.sin(a))), root = head.add(dir.scale(size * 0.3)), mid = head.add(out.scale(size * 0.5)).subtract(dir.scale(size * 0.5));
         Draw.beam(vc, pose, root, mid, size * 0.07F, 0xFFFFFF, alpha);
         Draw.beam(vc, pose, mid, head.add(out.scale(size * 0.85)).subtract(dir.scale(size * 1.7)), size * 0.04F, rgb, alpha * 0.6F);
      }
   }

   /** Knots of light that run along a steady beam or hang on a fading one. */
   static void knots(VertexConsumer vc, PoseStack pose, Vec3 from, Vec3 dir, double length, double gap, float run, float w, int rgb, float alpha, double clear) {
      int n = (int)Math.min(16, length / gap);
      for (int i = 0; i <= n; i++) {
         double d = (i + Mth.frac(run)) * gap;
         if (d > clear && d < length - 0.1) {
            double half = Math.min(gap * 0.16, length - d);
            Vec3 at = from.add(dir.scale(d));
            Draw.beam(vc, pose, at.subtract(dir.scale(half * 1.6)), at, w * 0.6F, rgb, alpha * 0.55F);
            Draw.beam(vc, pose, at, at.add(dir.scale(half)), w, 0xFFFFFF, alpha);
         }
      }
   }

   /** Six bars thrown out of the muzzle to the sides, the way gas leaves a brake. */
   static void vents(VertexConsumer vc, PoseStack pose, Vec3 at, Vec3 dir, Vec3 side, Vec3 up, float size, float t, int rgb, float alpha) {
      for (int i = 0; i < 6; i++) {
         double a = i * Math.PI / 3 + 0.3;
         Vec3 out = side.scale(Math.cos(a)).add(up.scale(Math.sin(a))).add(dir.scale(0.45));
         Draw.beam(vc, pose, at.add(out.scale(size * t * 0.3)), at.add(out.scale(size * (0.45 + t * 0.45))), size * 0.06F, i % 2 == 0 ? 0xFFFFFF : rgb, alpha);
      }
   }

   static void scar(Minecraft mc, Vec3 at, Vec3 way, int rgb, float size) {
      var hit = mc.level.clip(new ClipContext(at.subtract(way.scale(0.6)), at.add(way.scale(0.4)), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, mc.player));
      if (hit.getType() != HitResult.Type.BLOCK) {
         return;
      }
      for (Scar s : SCARS) {                                            // a steady beam keeps the same spot hot
         if (s.at.distanceToSqr(hit.getLocation()) < 0.02 + size * size * 0.03) {
            s.age = Math.min(s.age, 3);
            s.size = Math.min(1.6F, Math.max(s.size, size) + 0.01F);
            return;
         }
      }
      if (SCARS.size() >= MOST) {
         SCARS.remove(0);
      }
      Scar s = new Scar();
      s.at = hit.getLocation();
      s.out = Vec3.atLowerCornerOf(hit.getDirection().getNormal());
      s.rgb = rgb;
      s.size = size;
      s.life = 26 + Math.round(size * 26);
      s.seed = mc.level.random.nextLong();
      SCARS.add(s);
   }

   static void render(VertexConsumer vc, PoseStack pose, float partial, Vec3 cam) {
      for (Scar s : SCARS) {
         float t = (s.age + partial) / (s.life + 1), hot = 1 - t, open = Math.min(1, (s.age + partial) / 3);
         int rgb = t < 0.25F ? mix(0xFFFFFF, s.rgb, t * 4) : mix(s.rgb, 0xFF4A14, (t - 0.25F) / 0.75F);
         pose.pushPose();
         Vec3 at = s.at.add(s.out.scale(0.015)).subtract(cam);
         pose.translate(at.x, at.y, at.z);
         pose.mulPose(Shapes.along(s.out));
         pose.mulPose(Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, 0, 0.07F * s.size * (0.5F + 0.5F * hot), 10, 0, 1, rgb, hot);
         Draw.ring(vc, pose, 0.07F * s.size, 0.24F * s.size, 14, 0, 1, rgb, hot * hot * 0.22F);
         Random dice = new Random(s.seed);
         int n = 5 + Math.round(s.size * 2);
         for (int i = 0; i < n; i++) {                                  // cracks that run out, kink twice and cool from the ends in
            double a = i * Math.PI * 2 / n + dice.nextDouble() * 0.7;
            Vec3 last = new Vec3(Math.cos(a) * 0.05 * s.size, Math.sin(a) * 0.05 * s.size, 0);
            for (int k = 0; k < 3; k++) {
               a += (dice.nextDouble() - 0.5) * 1.3;
               double far = (0.06 + dice.nextDouble() * 0.11) * s.size * open;
               Vec3 next = last.add(Math.cos(a) * far, Math.sin(a) * far, 0);
               float left = Mth.clamp(hot * 3 - k * 0.7F, 0, 1);
               if (left > 0) {
                  Draw.beam(vc, pose, last, next, 0.013F * (1 - k * 0.25F) * (0.6F + 0.4F * s.size), rgb, left);
               }
               last = next;
            }
         }
         pose.popPose();
      }
   }
}
