package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.phys.Vec3;
import org.joml.Vector3f;

/** Soft round smoke. A puff can start as fire; it swells, greys, drifts up and thins out, and never covers the viewer's eyes. */
final class Puffs {
   private static final int MOST = 700;
   private static final int[] BLAZE = {0xFFF2C8, 0xFFB040, 0xFF6A14, 0x9A1C04};
   private static final RandomSource RANDOM = RandomSource.create();
   private static final List<Puff> ALL = new ArrayList<>();

   private static final class Puff {
      double x, y, z, xo, yo, zo, vx, vy, vz;
      float size, grow, hot, thick, shade;
      int age, life, seed;
      int[] heat;
      boolean spark;
   }

   private Puffs() {
   }

   static void clear() {
      ALL.clear();
   }

   /** hot: how much of its life it burns; shade: 0 is soot, 1 is steam. */
   static void add(Vec3 at, Vec3 push, float spread, float size, float grow, int life, float hot, float shade, float thick) {
      float much = dev.skyforge.ai.view.Look.much();
      if (much < 1 && RANDOM.nextFloat() > much) {
         return;
      }
      if (ALL.size() >= MOST * Math.max(1, much)) {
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
         p.vy = p.vy * 0.88 + (p.spark ? -0.012 : 0.0022);
         p.vz *= 0.88;
      }
   }

   /** A scrap of burning gas in a flame's own colours. */
   static void fire(Vec3 at, Vec3 push, float spread, float size, float grow, int life, int[] heat) {
      add(at, push, spread, size, grow, life, 1, 0, 0.75F);
      Puff p = ALL.get(ALL.size() - 1);
      p.heat = heat;
   }

   /** A bright speck that flies out and falls. */
   static void spark(Vec3 at, Vec3 push, int rgb) {
      add(at, push, 0.05F, 0.022F, 0, 16, 1, 0, 1);
      Puff p = ALL.get(ALL.size() - 1);
      p.spark = true;
      p.heat = new int[]{0xFFFFFF, rgb, rgb, Jets.mix(rgb, 0x801000, 0.7F)};
   }

   static void render(MultiBufferSource.BufferSource buffers, Vec3 cam, float partial) {
      if (ALL.isEmpty()) {
         return;
      }
      boolean pack = dev.skyforge.client.gfx.Gfx.shaderPack();
      Vector3f at = new Vector3f();
      for (boolean light : new boolean[]{false, true}) {
         VertexConsumer vc = Flames.twice(buffers).getBuffer(light ? Flames.gleam() : Flames.coat());
         for (Puff p : ALL) {
            at.set(Mth.lerp(partial, p.xo, p.x) - cam.x, Mth.lerp(partial, p.yo, p.y) - cam.y, Mth.lerp(partial, p.zo, p.z) - cam.z);
            float far = at.length(), t = (p.age + partial) / p.life, size = p.size + p.grow * (1 - (1 - t) * (1 - t));
            float near = Mth.clamp((far - size - 0.8F) / 2.4F, 0, 1), a = p.thick * near * Math.min(1, t * 8 + 0.35F) * (1 - t);
            if (near <= 0 || far > 140) {
               continue;
            }
            if (p.spark) {
               if (light) {
                  Vector3f way = new Vector3f((float)p.vx, (float)p.vy, (float)p.vz);
                  Flames.sprite(vc, at, way.lengthSquared() < 1.0E-6F ? null : way.normalize(), p.size, 3, Flames.HALO, 0, Flames.heat(p.heat, 0.3F + 0.7F * t), 1 - t * t);
               }
               continue;
            }
            float turn = p.seed + t * 0.8F * (p.seed % 2 == 0 ? 1 : -1), burn = p.hot <= 0 ? 0 : Mth.clamp(1 - t / p.hot, 0, 1);
            int lick = Flames.FLAME + (p.seed + p.age / 2) % 16;
            int[] heat = p.heat == null ? BLAZE : p.heat;
            if (light) {
               if (burn > 0.3F) {
                  Flames.sprite(vc, at, null, size * 0.75F, 1, lick, turn, Flames.heat(heat, 0.55F - 0.4F * burn), a * (burn - 0.3F) * Flames.light());
               }
               continue;
            }
            if (burn < 0.75F && p.heat == null) {
               int grey = (int)Mth.lerp(p.shade, 84 + 60 * t, 232 + 20 * t);
               Flames.lamp = pack ? 0xF00000 : 0xF000F0;                // or a pack lights it like a torch, and steam turns pink
               Flames.sprite(vc, at, null, size * 1.35F, 1, Flames.SMOKE + p.seed % 16, turn, grey << 16 | grey << 8 | Math.min(255, grey + 5), a * 0.95F * (1 - burn));
               Flames.lamp = 0xF000F0;
            }
            if (burn > 0) {
               Flames.sprite(vc, at, null, size * 1.25F, 1, lick, turn, Flames.heat(heat, 0.45F + 0.55F * (1 - burn)), a * Math.min(1, burn * 2));
            }
         }
         buffers.endBatch(light ? Flames.gleam() : Flames.coat());
      }
   }
}
