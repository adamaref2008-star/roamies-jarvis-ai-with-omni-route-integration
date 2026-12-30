package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** Soft round smoke. A puff can start as fire; it swells, greys, drifts up and thins out, and never covers the viewer's eyes. */
final class Puffs {
   private static final int MOST = 500, SIDES = 10;
   private static final RandomSource RANDOM = RandomSource.create();
   private static final List<Puff> ALL = new ArrayList<>();

   private static final class Puff {
      double x, y, z, xo, yo, zo, vx, vy, vz;
      float size, grow, hot, thick, shade;
      int age, life, seed;
   }

   private Puffs() {
   }

   static void clear() {
      ALL.clear();
   }

   /** hot: how much of its life it burns; shade: 0 is soot, 1 is steam. */
   static void add(Vec3 at, Vec3 push, float spread, float size, float grow, int life, float hot, float shade, float thick) {
      if (ALL.size() >= MOST) {
         ALL.remove(0);
      }
      Puff p = new Puff();
      p.x = p.xo = at.x + RANDOM.nextGaussian() * size * 0.25;
      p.y = p.yo = at.y + RANDOM.nextGaussian() * size * 0.25;
      p.z = p.zo = at.z + RANDOM.nextGaussian() * size * 0.25;
      p.vx = push.x + RANDOM.nextGaussian() * spread;
      p.vy = push.y + RANDOM.nextGaussian() * spread;
      p.vz = push.z + RANDOM.nextGaussian() * spread;
      p.size = size * (0.8F + RANDOM.nextFloat() * 0.4F);
      p.grow = grow;
      p.life = (int)(life * (0.75F + RANDOM.nextFloat() * 0.5F));
      p.hot = hot;
      p.shade = shade;
      p.thick = thick;
      p.seed = RANDOM.nextInt(1000);
      ALL.add(p);
   }

   static void tick() {
      ALL.removeIf(p -> ++p.age >= p.life);
      for (Puff p : ALL) {
         p.xo = p.x;
         p.yo = p.y;
         p.zo = p.z;
         p.x += p.vx;
         p.y += p.vy;
         p.z += p.vz;
         p.vx *= 0.88;
         p.vy = p.vy * 0.88 + 0.0022;
         p.vz *= 0.88;
      }
   }

   static void render(MultiBufferSource.BufferSource buffers, Vec3 cam, Quaternionf face, float partial) {
      if (ALL.isEmpty()) {
         return;
      }
      VertexConsumer vc = Gfx.shaderPack() ? Gfx.fire(buffers) : buffers.getBuffer(SuitTypes.FIRE);
      Vector3f right = new Vector3f(1, 0, 0).rotate(face), up = new Vector3f(0, 1, 0).rotate(face);
      for (Puff p : ALL) {
         float x = (float)(Mth.lerp(partial, p.xo, p.x) - cam.x), y = (float)(Mth.lerp(partial, p.yo, p.y) - cam.y), z = (float)(Mth.lerp(partial, p.zo, p.z) - cam.z);
         float far = Mth.sqrt(x * x + y * y + z * z), t = (p.age + partial) / p.life, size = p.size + p.grow * (1 - (1 - t) * (1 - t));
         float near = Mth.clamp((far - size - 0.8F) / 2.4F, 0, 1);
         if (near <= 0 || far > 140) {
            continue;
         }
         float burn = p.hot <= 0 ? 0 : Mth.clamp(1 - t / p.hot, 0, 1), a = p.thick * near * Math.min(1, t * 8 + 0.35F) * (1 - t) * (burn > 0 ? 1 : 0.9F);
         int grey = (int)Mth.lerp(p.shade, 62 + 55 * t, 226 + 24 * t), smoke = grey << 16 | grey << 8 | Math.min(255, grey + 5);
         int body = mix(smoke, 0xFF7A22, burn), heart = mix(mix(smoke, 0xFFFFFF, 0.16F), 0xFFE9A8, burn), low = mix(mix(smoke, 0, 0.3F), 0xE03A08, burn);
         float lx = 0, ly = 0, lr = 0;
         for (int i = 0; i <= SIDES; i++) {
            float turn = i * Mth.TWO_PI / SIDES + p.seed + t * 0.7F * (p.seed % 2 == 0 ? 1 : -1), c = Mth.cos(turn), s = Mth.sin(turn);
            float r = size * (1 + 0.13F * Mth.sin(i % SIDES * 2.4F + p.seed));
            if (i > 0) {
               // the heart, then a rim that melts away
               four(vc, x, y, z, right, up, 0, 0, heart, a, lx * lr * 0.5F, ly * lr * 0.5F, ly < 0 ? low : body, a * 0.72F, c * r * 0.5F, s * r * 0.5F, s < 0 ? low : body, a * 0.72F, 0, 0, heart, a);
               four(vc, x, y, z, right, up, lx * lr * 0.5F, ly * lr * 0.5F, ly < 0 ? low : body, a * 0.72F, lx * lr, ly * lr, body, 0, c * r, s * r, body, 0, c * r * 0.5F, s * r * 0.5F, s < 0 ? low : body, a * 0.72F);
            }
            lx = c;
            ly = s;
            lr = r;
         }
      }
      buffers.endLastBatch();
   }

   private static void four(VertexConsumer vc, float x, float y, float z, Vector3f r, Vector3f u, float ax, float ay, int ac, float aa, float bx, float by, int bc, float ba, float cx, float cy, int cc,
      float ca, float dx, float dy, int dc, float da) {
      one(vc, x, y, z, r, u, ax, ay, ac, aa);
      one(vc, x, y, z, r, u, bx, by, bc, ba);
      one(vc, x, y, z, r, u, cx, cy, cc, ca);
      one(vc, x, y, z, r, u, dx, dy, dc, da);
   }

   private static void one(VertexConsumer vc, float x, float y, float z, Vector3f r, Vector3f u, float a, float b, int rgb, float alpha) {
      vc.addVertex(x + r.x * a + u.x * b, y + r.y * a + u.y * b, z + r.z * a + u.z * b).setColor(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, (int)(Mth.clamp(alpha, 0, 1) * 255));
   }

   private static int mix(int a, int b, float k) {
      return Jets.mix(a, b, k);
   }
}
