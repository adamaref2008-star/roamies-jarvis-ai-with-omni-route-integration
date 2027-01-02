package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.PlasmaBall;
import dev.skyforge.ai.gear.Steam;
import dev.skyforge.ai.view.Look;
import dev.skyforge.client.Draw;
import dev.skyforge.net.BeamPayload;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaternionf;

/** What leaves the blasters: each one's own muzzle, its own line through the air, and what happens where it really hit. */
final class Volley {
   private Volley() {
   }

   static boolean ours(BeamPayload b) {
      return b.width() == Gun.BURST_OPEN || b.width() == Gun.JUMP || Gun.of(b.width()) != null;
   }

   static int life(BeamPayload b) {
      Gun g = Gun.of(b.width());
      if (b.width() == Gun.JUMP) {
         return 6;
      }
      return g == null ? 9 : switch (g) {
         case PRECISION -> 11;
         case PARTICLE -> 13;
         case CANNON -> 14;
         case BOW -> 9;
         case BEAM -> 4;                                                    // the next one is here long before that, even over a bad line
         case RAPID -> 4;
         default -> 6;
      };
   }

   // ── where it hit ──

   static void landed(Minecraft mc, BeamPayload b) {
      Gun g = Gun.of(b.width());
      boolean ball = g == null;
      if (b.width() == Gun.JUMP) {
         for (int i = 0; i < 5; i++) {
            Puffs.spark(b.to(), new Vec3(mc.level.random.nextGaussian(), mc.level.random.nextGaussian(), mc.level.random.nextGaussian()).scale(0.08), b.color());
         }
         return;
      }
      if (g == Gun.PLASMA) {
         return;                                                            // it has only just left
      }
      Vec3 way = b.to().subtract(b.from()).normalize(), at = b.to();
      Vec3 wet = Steam.meets(mc.level, mc.player, ball ? at.subtract(way.scale(1.6)) : b.from(), at);
      boolean steady = g == Gun.BEAM || g == Gun.RAPID || g == Gun.BARRELS || g == Gun.FLOAT || g == Gun.DUAL;
      if (wet != null && (!steady || mc.level.getGameTime() % 6 == 0)) {
         Wake.boil(mc, wet, ball || g == Gun.PARTICLE || g == Gun.CANNON ? 2 : 0);
      }
      if (!b.impact() || wet != null && !ball) {
         return;
      }
      float size = ball ? 2.2F : g == Gun.CANNON ? 1.9F : g == Gun.BARRELS ? 0.32F : g == Gun.PARTICLE ? 1.5F : g == Gun.PRECISION ? 0.8F : g == Gun.BEAM ? 0.25F : 0.45F;
      LivingEntity struck = null;
      double best = 0.5;                                                    // a hit on something alive ends exactly in the middle of it
      for (LivingEntity e : mc.level.getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 4, 4, 4))) {
         double d = e.getBoundingBox().getCenter().distanceToSqr(at);
         if (d < best && !ball) {
            best = d;
            struck = e;
         }
      }
      Vec3 back = way.scale(-1);
      var dice = mc.level.random;
      int many = Math.max(1, Math.round(size * 9 * Math.min(1.3F, Look.much())));
      if (struck != null) {
         Vec3 skin = struck.getBoundingBox().clip(b.from(), at).orElse(at);
         boolean shield = struck.isBlocking() || Motion.of(struck).guard > 0.5F;
         if (shield) {                                                      // it spreads over the shield and runs off the edge
            Vec3 front = skin.add(back.scale(0.5));
            Shots.ring(front, way, 0xFFFFFF, 0.1F, 0.5F + size * 0.5F, 6);
            Shots.ring(front, way, b.color(), 0.2F, 0.9F + size * 0.6F, 10);
         } else if (struck.getArmorValue() > 0) {                           // off metal: hard, hot and glancing
            for (int i = 0; i < many; i++) {
               Puffs.spark(skin, back.scale(0.12).add(dice.nextGaussian() * 0.12, 0.06 + dice.nextGaussian() * 0.1, dice.nextGaussian() * 0.12), i % 3 == 0 ? b.color() : 0xFFC060);
            }
            Shots.ring(skin, back, 0xFFD9A0, 0.05F, 0.25F + size * 0.3F, 4);
         } else {
            for (int i = 0; i < many; i++) {
               Puffs.spark(skin, new Vec3(dice.nextGaussian(), dice.nextGaussian(), dice.nextGaussian()).scale(0.05 + 0.05 * size), b.color());
            }
            Shots.ring(skin, back, b.color(), 0.1F, 0.4F + size * 0.4F, 6);
         }
         return;
      }
      var block = mc.level.getBlockState(BlockPos.containing(at.add(way.scale(0.1))));
      if (!block.isAir()) {
         for (int i = 0; i < many; i++) {
            Vec3 out = back.scale(0.15 + 0.1 * size).add(dice.nextGaussian() * 0.1 * size, dice.nextDouble() * 0.15, dice.nextGaussian() * 0.1 * size);
            mc.level.addParticle(new BlockParticleOption(ParticleTypes.BLOCK, block), at.x, at.y, at.z, out.x, out.y, out.z);
         }
      }
      Strike.scar(mc, at, way, b.color(), ball ? 1.6F : g == Gun.CANNON || g == Gun.PARTICLE ? 1.45F : g == Gun.PRECISION ? 0.9F : g == Gun.BARRELS || g == Gun.BEAM ? 0.5F : 0.65F);
      if (g != Gun.BEAM || mc.level.getGameTime() % 3 == 0) {
         for (int i = 0; i < many / 2 + 1; i++) {
            Puffs.spark(at.add(back.scale(0.08)), back.scale(0.1).add(dice.nextGaussian() * 0.08, dice.nextGaussian() * 0.08 + 0.05, dice.nextGaussian() * 0.08), b.color());
         }
         Shots.ring(at.add(back.scale(0.05)), back, b.color(), 0.05F, 0.3F + size * 0.55F, 5 + Math.round(size * 2));
      }
      if (ball || g == Gun.PARTICLE || g == Gun.CANNON) {
         Lamps.flash(at);
         Shots.ring(at, new Vec3(0, 1, 0), 0xFFFFFF, 0.2F, size * 1.5F, 7);
         Shots.ring(at, new Vec3(0, 1, 0), b.color(), 0.3F, size * 1.9F, 11);
         for (int i = 0; i < 10 * Math.min(1.3F, Look.much()); i++) {
            Vec3 out = new Vec3(dice.nextGaussian(), dice.nextGaussian() * 0.7 + 0.3, dice.nextGaussian()).normalize().scale(0.05 + dice.nextDouble() * 0.12 * size);
            Puffs.fire(at.add(out), out, 0.02F, 0.3F * size * 0.6F, 0.7F * size * 0.6F, 14, new int[]{0xFFFFFF, b.color(), b.color(), 0x202020});
         }
      }
   }

   // ── its line through the air ──

   /** The line a fast shot leaves hanging for a moment: brightest at the muzzle, so a shot into the open still shows. */
   private static void tracer(VertexConsumer vc, PoseStack pose, Vec3 from, Vec3 dir, double length, float w, int rgb, float alpha, float eye) {
      if (alpha <= 0.02F) {
         return;
      }
      double start = eye < 1 ? 0.6 : 0.1, far = Math.min(length, 24);
      for (int i = 0; i < 4 && start < far; i++) {
         Vec3 a = from.add(dir.scale(start + (far - start) * i / 4)), c = from.add(dir.scale(start + (far - start) * (i + 1) / 4));
         float k = alpha * (1 - i * 0.2F) * (0.4F + 0.6F * eye);
         Draw.beam(vc, pose, a, c, w, rgb, k * 0.7F);
         Draw.beam(vc, pose, a, c, w * 0.4F, 0xFFFFFF, k);
      }
   }

   static void draw(VertexConsumer vc, PoseStack pose, BeamPayload b, float t, int life, float time, Vec3 cam, Quaternionf face) {
      Vec3 from = b.from().subtract(cam), path = b.to().subtract(b.from()), dir = path.normalize(), to = from.add(path);
      double length = path.length();
      Gun g = Gun.of(b.width());
      int rgb = b.color();
      float fade = Mth.clamp(1 - t / (life + 1), 0, 1), eye = from.lengthSqr() < 2.5 ? 0.35F : 1;      // from your own arm it must not hide what you aim at
      if (b.width() == Gun.JUMP) {                                          // lightning: another path every other tick
         Vec3 last = from;
         int n = Math.max(3, (int)(length * 2.2)), beat = (int)t / 2;
         for (int i = 1; i <= n; i++) {
            double w = i == n ? 0 : 0.28, sx = Math.sin(beat * 31.7 + i * 12.9 + b.to().x) * w, sy = Math.sin(beat * 17.3 + i * 7.7 + b.to().z) * w, sz = Math.sin(beat * 23.1 + i * 5.1) * w;
            Vec3 next = from.add(path.scale(i / (double)n)).add(sx, sy, sz);
            Draw.beam(vc, pose, last, next, 0.05F, rgb, fade * 0.55F);
            Draw.beam(vc, pose, last, next, 0.018F, 0xFFFFFF, fade);
            last = next;
         }
         orb(vc, pose, to, 0.35F * fade, rgb, fade * 0.7F);
         return;
      }
      if (g == null) {                                                      // the plasma ball, letting go
         float k = Math.min(1, t / 4);
         orb(vc, pose, to, (0.5F + 1.5F * k), rgb, fade * 0.45F);
         orb(vc, pose, to, (0.35F + 0.8F * k) * (1 - k * 0.5F), 0xFFFFFF, fade * 0.8F);
         star(vc, pose, to, face, 1.1F + 0.9F * k, b.to().x * 5, rgb, fade);
         return;
      }
      Vec3 side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = dir.cross(side);
      int level = g.level(b.width());
      switch (g) {
         case PRECISION -> {                                                // a needle the whole way at once, and small rings left along it
            float w = 0.012F + 0.006F * level, hot = Math.max(0, 1 - t / 3);
            Vec3 near = from.add(dir.scale(Math.min(length, eye < 1 ? 0.5 : 0)));
            Draw.beam(vc, pose, near, to, w * (1 + 3 * hot), rgb, 0.75F * fade * fade + 0.2F * hot);
            Draw.beam(vc, pose, near, to, w * (0.5F + hot), 0xFFFFFF, fade * fade);
            for (int i = 0; i < 7; i++) {
               double d = 1.2 + i * 2.6;
               if (d < length) {
                  ring(vc, pose, from.add(dir.scale(d)), dir, (0.06F + t * 0.016F) * (1 + 0.14F * level), 0.25F, rgb, fade * (1 - i * 0.11F) * (i == 0 ? eye : 1));
               }
            }
            Strike.knots(vc, pose, from, dir, Math.min(length, 30), 1.9, t * 0.3F, 0.02F + 0.008F * level, rgb, fade, eye < 1 ? 1.6 : 0.4);
            if (t < 2) {
               Strike.cone(vc, pose, to, dir, side, up, 0.4F + 0.12F * level, t, 6, rgb, 1 - t / 2);
            }
            if (t < 2.5F) {
               star(vc, pose, from, face, (0.13F + 0.04F * level) * eye, b.to().x, rgb, 1 - t / 2.5F);
            }
         }
         case BOW -> {                                                      // the arrow itself, and the two threads it draws behind it
            double head = length * Math.min(1, (t + 0.5) / 3), tail = Math.max(eye < 1 ? 0.5 : 0, head - 4 - level);
            if (head > tail) {
               float gone = Mth.clamp((t - 2.5F) / 3.5F, 0, 1);
               Strike.comet(vc, pose, from.add(dir.scale(tail)), from.add(dir.scale(head)), 0.07F + 0.014F * level, rgb, 1 - gone);
               Vec3 tip = from.add(dir.scale(head));
               for (int i = 0; i < 4; i++) {
                  Vec3 out = side.scale(Math.cos(i * Math.PI / 2)).add(up.scale(Math.sin(i * Math.PI / 2)));
                  Draw.beam(vc, pose, tip, tip.subtract(dir.scale(0.55)).add(out.scale(0.17)), 0.022F, rgb, 1 - gone);
               }
            }
            double far = Math.min(head, 26);
            for (int k = 0; k < 2; k++) {
               Vec3 last = null;
               for (int i = 0; i <= 40; i++) {
                  double d = far * i / 40, a = d * 1.2 + k * Math.PI, r = (0.05 + t * 0.018) * Math.min(1, d);
                  Vec3 at = from.add(dir.scale(d)).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
                  if (last != null) {
                     Draw.beam(vc, pose, last, at, 0.01F, k == 0 ? 0xFFFFFF : rgb, fade * fade * 0.65F * (d < 1.4 ? eye : 1));
                  }
                  last = at;
               }
            }
            if (t < 3) {
               ring(vc, pose, from.add(dir.scale(0.3)), dir, (0.1F + t * 0.07F) * eye, 0.25F, rgb, 1 - t / 3);
            }
         }
         case RAPID, BARRELS, FLOAT -> {                                    // short darts
            double head = length * Math.min(1, (t + 0.4) / 3), tail = Math.max(eye < 1 ? 0.5 : 0, head - Math.max(5, length * 0.5));
            tracer(vc, pose, from, dir, length, 0.022F, rgb, 1 - t / 4, eye);
            if (t < 3.2F && head > tail) {
               Strike.comet(vc, pose, from.add(dir.scale(tail)), from.add(dir.scale(head)), 0.055F, rgb, 1);
               if (head > 2) {
                  Strike.cone(vc, pose, from.add(dir.scale(head)), dir, side, up, 0.16F, t * 2, 3, rgb, 0.7F);
               }
            }
            if (t < 2) {
               star(vc, pose, from, face, 0.11F * (0.5F + 0.5F * eye) * 1.4F, b.to().x * 9, rgb, (1 - t / 2) * (0.5F + 0.5F * eye));
            }
         }
         case BURST, DUAL -> {                                              // a fat slug with a collar on it
            double head = length * Math.min(1, (t + 0.3) / 2.6), tail = Math.max(eye < 1 ? 0.5 : 0, head - Math.max(3.2, length * 0.4));
            tracer(vc, pose, from, dir, length, 0.034F, rgb, 1 - t / 5, eye);
            if (t < 2.8F && head > tail) {
               Strike.comet(vc, pose, from.add(dir.scale(tail)), from.add(dir.scale(head)), 0.085F, rgb, 1);
               if (head > 1.5) {
                  Strike.cone(vc, pose, from.add(dir.scale(head)), dir, side, up, 0.28F, t * 1.6F, 4, rgb, 0.85F);
               }
               for (int i = 0; i < 2; i++) {
                  if (head > 1.5 + i) {
                     ring(vc, pose, from.add(dir.scale(head - 0.3 - i * 0.7)), dir, 0.16F - 0.04F * i, 0.3F, rgb, 0.9F);
                  }
               }
            }
            if (t < 5) {
               ring(vc, pose, from.add(dir.scale(0.2 + t * 0.06)), dir, (0.07F + t * 0.045F) * (0.4F + 0.6F * eye), 0.25F, rgb, (1 - t / 5) * (0.4F + 0.6F * eye));
            }
            if (t < 2) {
               star(vc, pose, from, face, 0.17F * eye, b.to().y * 9, rgb, 1 - t / 2);
            }
         }
         case PLASMA -> {                                                   // nothing but the breath of the cannon: two rings and a flash
            for (int i = 0; i < 3; i++) {
               float k = Mth.clamp((t - i) / 5, 0, 1);
               if (t > i && k < 1) {
                  ring(vc, pose, from.add(dir.scale(0.3 + k * 0.5)), dir, (0.12F + k * (0.75F - 0.16F * i)) * (0.35F + 0.65F * eye), 0.22F, i == 1 ? 0xFFFFFF : rgb, (1 - k) * 0.85F * (0.4F + 0.6F * eye));
               }
            }
            if (t < 3) {
               star(vc, pose, from, face, 0.42F * eye, b.from().x * 7, rgb, 1 - t / 3);
            }
         }
         case CANNON -> {                                                   // one heavy slug with a wake that swells behind it, and a collar of fire at the mouth
            double head = length * Math.min(1, (t + 0.5) / 3.2), tail = Math.max(eye < 1 ? 0.6 : 0, head - 7);
            float w = 0.11F + 0.03F * level;
            if (t < 4 && head > tail) {
               Strike.comet(vc, pose, from.add(dir.scale(tail)), from.add(dir.scale(head)), w * 1.25F, rgb, 1);
               if (head > 2) {
                  Strike.cone(vc, pose, from.add(dir.scale(head)), dir, side, up, 0.6F + 0.12F * level, t * 0.8F, 8, rgb, 0.9F);
               }
            }
            for (int i = 0; i < 9; i++) {
               double d = 1.4 + i * 2.2;
               if (d < head) {
                  ring(vc, pose, from.add(dir.scale(d)), dir, (0.14F + t * 0.05F) * (1 + 0.15F * level), 0.3F, i % 2 == 0 ? rgb : 0xFFFFFF, fade * fade * (1 - i * 0.08F) * (i == 0 ? eye : 1));
               }
            }
            if (t < 5) {
               Strike.vents(vc, pose, from.add(dir.scale(0.2)), dir, side, up, 0.8F * eye, t * 0.8F, rgb, (1 - t / 5) * (0.4F + 0.6F * eye));
            }
            if (t < 4) {
               star(vc, pose, from, face, (0.5F + 0.1F * level) * eye, b.to().x * 3, rgb, 1 - t / 4);
               ring(vc, pose, from.add(dir.scale(0.25)), dir, (0.2F + t * 0.16F) * eye, 0.3F, 0xFFFFFF, 1 - t / 4);
            }
         }
         case PARTICLE -> {                                                 // a solid column, a coil that loosens, and a vortex at the mouth
            float w = 0.05F + 0.022F * level, hot = Math.max(0, 1 - t / 5);
            Vec3 near = from.add(dir.scale(Math.min(length, eye < 1 ? 0.55 : 0)));
            if (hot > 0) {
               if (eye == 1) {
                  Draw.beam(vc, pose, near, to, w * 2.4F * hot, rgb, 0.25F);
               }
               Draw.beam(vc, pose, near, to, w * 1.3F * hot, rgb, 0.8F);
               Draw.beam(vc, pose, near, to, w * 0.6F * hot, 0xFFFFFF, 1);
            }
            double wound = Math.min(length, 20);
            int n = (int)(wound * 3);
            for (int k = 0; k < 3; k++) {
               Vec3 last = null;
               for (int i = 0; i <= n; i++) {
                  double d = wound * i / Math.max(1, n), a = d * 1.5 + t * 0.5 + k * Mth.TWO_PI / 3, r = (w * 2 + t * 0.02) * Math.min(1, d * 0.9);
                  Vec3 at = from.add(dir.scale(d)).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
                  if (last != null) {
                     Draw.beam(vc, pose, last, at, 0.02F * fade, k == 0 ? 0xFFFFFF : rgb, fade * fade * 0.8F * (float)Math.min(1, (20.5 - d) / 6) * (d < 1.5 ? eye : 1));
                  }
                  last = at;
               }
            }
            Strike.knots(vc, pose, from, dir, Math.min(length, 30), 1.5, t * 0.35F, w * 0.9F * fade, rgb, fade, eye < 1 ? 1.6 : 0.4);
            if (t < 5) {
               Strike.vents(vc, pose, from.add(dir.scale(0.15)), dir, side, up, 0.55F * eye, t * 0.7F, rgb, (1 - t / 5) * (0.4F + 0.6F * eye));
            }
            for (int i = 0; i < 4; i++) {
               float k = Mth.clamp((t - i * 0.6F) / 7, 0, 1);
               if (k > 0 && k < 1) {
                  ring(vc, pose, from.add(dir.scale(0.35 + i * 0.55)), dir, (0.1F + k * (0.5F - 0.09F * i)) * (0.35F + 0.65F * eye), 0.3F, i % 2 == 0 ? rgb : 0xFFFFFF, (1 - k) * (0.35F + 0.65F * eye));
               }
            }
            if (t < 3) {
               star(vc, pose, from, face, 0.36F * eye, b.from().z * 7, rgb, 1 - t / 3);
            }
         }
         default -> {                                                       // the beam: sent afresh every tick, so it never flickers out
            Vec3 near = from.add(dir.scale(Math.min(length, eye < 1 ? 0.45 : 0)));
            float beat = (1 + 0.12F * Mth.sin(time * 2.3F)) * Mth.clamp((5 - t) / 2.5F, 0, 1);      // once it is let go it thins out
            Draw.beam(vc, pose, near, to, 0.075F * beat * (0.55F + 0.45F * eye), rgb, 0.4F);
            Draw.beam(vc, pose, near, to, 0.034F * beat, rgb, 0.9F);
            Draw.beam(vc, pose, near, to, 0.017F * Math.min(1, beat), 0xFFFFFF, 1);
            Strike.knots(vc, pose, from, dir, Math.min(length, 26), 1.7, time * 0.42F, 0.05F * Math.min(1, beat), rgb, Math.min(1, beat), eye < 1 ? 1.3 : 0.2);
            double wound = Math.min(length, 16);
            int n = (int)(wound * 3);
            for (int k = 0; k < 2; k++) {
               Vec3 last = null;
               for (int i = 0; i <= n; i++) {
                  double d = wound * i / Math.max(1, n), a = d * 2.1 - time * 1.1 + k * Math.PI, r = 0.07 * Math.min(1, d);
                  Vec3 at = from.add(dir.scale(d)).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
                  if (last != null) {
                     Draw.beam(vc, pose, last, at, 0.009F, k == 0 ? 0xFFFFFF : rgb, 0.6F * (float)Math.min(1, (16.5 - d) / 5) * (d < 1.2 ? eye : 1));
                  }
                  last = at;
               }
            }
            for (int i = 0; i < 2; i++) {
               ring(vc, pose, from.add(dir.scale(0.15 + i * 0.2)), dir, (0.13F - 0.05F * i) * beat * (0.4F + 0.6F * eye), 0.3F, rgb, 0.7F * eye);
            }
            star(vc, pose, from, face, 0.12F * eye * beat, Math.floor(time) * 1.3, rgb, 0.7F);
            if (b.impact()) {
               star(vc, pose, to.subtract(dir.scale(0.05)), face, 0.3F * beat, Math.floor(time) * 2.1, rgb, 0.9F);
               ring(vc, pose, to.subtract(dir.scale(0.06)), dir, 0.16F + 0.12F * Mth.frac(time * 0.25F), 0.25F, rgb, 1 - Mth.frac(time * 0.25F));
            }
         }
      }
   }

   private static void orb(VertexConsumer vc, PoseStack pose, Vec3 at, float r, int rgb, float alpha) {
      pose.pushPose();
      pose.translate(at.x, at.y, at.z);
      Draw.orb(vc, pose, r, rgb, alpha);
      pose.popPose();
   }

   private static void ring(VertexConsumer vc, PoseStack pose, Vec3 at, Vec3 dir, float r, float thick, int rgb, float alpha) {
      if (alpha <= 0.01F) {
         return;
      }
      pose.pushPose();
      pose.translate(at.x, at.y, at.z);
      pose.mulPose(Shapes.along(dir));
      pose.mulPose(Axis.XP.rotationDegrees(90));
      Draw.ring(vc, pose, r * (1 - thick), r, 26, 0, 1, rgb, alpha);
      pose.popPose();
   }

   private static void star(VertexConsumer vc, PoseStack pose, Vec3 at, Quaternionf face, float size, double seed, int rgb, float alpha) {
      Shots.flash(vc, pose, at, face, size, seed, rgb, alpha);
   }

   // ── the plasma ball ──

   static final class Ball extends EntityRenderer<PlasmaBall> {
      Ball(EntityRendererProvider.Context c) {
         super(c);
      }

      @Override
      public boolean shouldRender(PlasmaBall b, Frustum f, double x, double y, double z) {
         return true;
      }

      @Override
      public void render(PlasmaBall b, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light) {
         // drawn with the shots, which are kept in front of water
      }

      static void draw(PlasmaBall b, float partial, PoseStack pose, VertexConsumer vc, Vec3 cam) {
         Vec3 here = b.getPosition(partial);
         float time = b.tickCount + partial, near = Mth.clamp(((float)here.distanceTo(cam) - 0.8F) / 5, 0, 1), r = b.size() * Mth.lerp(near, 0.4F, 1);
         int rgb = b.color();
         Vec3 v = b.getDeltaMovement(), dir = v.lengthSqr() < 1.0E-4 ? new Vec3(0, 0, 1) : v.normalize();
         pose.pushPose();
         pose.translate(here.x - cam.x, here.y - cam.y + 0.25, here.z - cam.z);
         Draw.orb(vc, pose, r * (1.55F + 0.12F * Mth.sin(time * 1.3F)), rgb, 0.3F * Mth.lerp(near, 0.3F, 1));
         Draw.orb(vc, pose, r, rgb, 0.85F);
         Draw.orb(vc, pose, r * 0.55F, 0xFFFFFF, 1);
         for (int i = 0; i < 3; i++) {                                      // the shell: three hoops tumbling round it
            pose.pushPose();
            pose.mulPose(Axis.YP.rotation(time * (0.4F + 0.13F * i) + i * 2));
            pose.mulPose(Axis.XP.rotation(time * 0.31F * (i == 1 ? -1 : 1) + i));
            Draw.ring(vc, pose, r * 1.22F, r * 1.4F, 20, time * 0.2F, 0.72F, i == 1 ? 0xFFFFFF : rgb, 0.75F);
            pose.popPose();
         }
         java.util.Random dice = new java.util.Random((long)(time * 0.5F) * 31 + b.getId());
         for (int i = 0; i < 4; i++) {
            double yaw = dice.nextDouble() * 6.283, tilt = (dice.nextDouble() - 0.5) * 2.4;
            Vec3 last = new Vec3(Math.cos(yaw) * Math.cos(tilt), Math.sin(tilt), Math.sin(yaw) * Math.cos(tilt)).scale(r * 0.9);
            for (int k = 0; k < 4; k++) {
               yaw += (dice.nextDouble() - 0.5) * 1.5;
               tilt += (dice.nextDouble() - 0.5) * 1.1;
               Vec3 next = new Vec3(Math.cos(yaw) * Math.cos(tilt), Math.sin(tilt), Math.sin(yaw) * Math.cos(tilt)).scale(r * (k == 3 ? 1.9 : 1.15 + 0.15 * k));
               Draw.beam(vc, pose, last, next, r * 0.035F, k % 2 == 0 ? 0xFFFFFF : rgb, 0.9F);
               last = next;
            }
         }
         for (int i = 1; i < 6; i++) {                                      // and what it drags behind it
            Vec3 back = dir.scale(-i * r * 1.25 * Math.min(1, time / 4));
            pose.pushPose();
            pose.translate(back.x, back.y, back.z);
            Draw.orb(vc, pose, r * (0.9F - i * 0.14F), rgb, (0.5F - i * 0.08F) * Mth.lerp(near, 0.3F, 1));
            pose.popPose();
         }
         pose.popPose();
         if (b.level() instanceof net.minecraft.client.multiplayer.ClientLevel level && near > 0.4F && level.random.nextFloat() < 0.25F * Look.much()) {
            Puffs.spark(b.getPosition(partial).add(0, 0.25, 0), dir.scale(-0.05).add(level.random.nextGaussian() * 0.04, level.random.nextGaussian() * 0.04, level.random.nextGaussian() * 0.04), rgb);
         }
      }

      @Override
      public ResourceLocation getTextureLocation(PlasmaBall b) {
         return ResourceLocation.withDefaultNamespace("textures/misc/white.png");
      }
   }
}
