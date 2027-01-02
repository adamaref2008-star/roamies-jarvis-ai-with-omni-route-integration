package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.FlightController;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** What jets do to water under them: rings running out over it, spray when they are low, and a wake at speed. */
final class Wake {
   private static final int REACH = 9, MOST = 320;

   private static final class Ring {
      double x, y, z;
      float from, to, power;
      double vx, vz;                         // foam lines drift out sideways
      int age, life, rgb = -1;              // a colour: light on the ground instead of a wave on water
   }

   private static final List<Ring> RINGS = new ArrayList<>();

   private Wake() {
   }

   static void clear() {
      RINGS.clear();
   }

   /** Height of the water's surface under a point, or NaN. */
   static double surface(ClientLevel level, double x, double y, double z) {
      BlockPos.MutableBlockPos at = BlockPos.containing(x, y, z).mutable();
      for (int i = 0; i <= REACH; i++, at.move(0, -1, 0)) {
         var fluid = level.getFluidState(at);
         if (fluid.is(FluidTags.WATER)) {
            return i == 0 && level.getFluidState(at.above()).is(FluidTags.WATER) ? Double.NaN : at.getY() + fluid.getHeight(level, at);
         }
         if (!level.getBlockState(at).getCollisionShape(level, at).isEmpty()) {
            return Double.NaN;
         }
      }
      return Double.NaN;
   }

   /** Steam bursting out of the water where a blaster shot goes in, with the surface thrown back round it. */
   static void boil(Minecraft mc, Vec3 at, int strength) {
      var dice = mc.level.random;
      float r = dev.skyforge.ai.gear.Steam.reach(strength), big = 0.5F + strength * 0.35F;
      for (int i = 0; i < 10 + strength * 7; i++) {              // a ring of steam rolling outwards
         double a = dice.nextDouble() * Math.PI * 2, out = 0.05 + 0.05 * strength;
         Puffs.add(at.add(Math.cos(a) * r * 0.5, 0.2, Math.sin(a) * r * 0.5), new Vec3(Math.cos(a) * out, 0.04 + dice.nextDouble() * 0.06, Math.sin(a) * out), 0.015F, 0.35F * big, 0.9F * big, 26 + strength * 5, 0, 1, 0.42F);
      }
      for (int i = 0; i < 6 + strength * 6; i++) {               // and a column going up out of the middle
         Puffs.add(at.add(dice.nextGaussian() * r * 0.2, 0.2 + i * 0.05, dice.nextGaussian() * r * 0.2), new Vec3(0, 0.1 + dice.nextDouble() * (0.12 + 0.07 * strength), 0), 0.02F, 0.4F * big, 1.1F * big, 34 + strength * 7, 0, 1, 0.5F);
      }
      for (int i = 0; i < 16 + strength * 14; i++) {
         double a = dice.nextDouble() * Math.PI * 2, push = 0.15 + dice.nextDouble() * 0.12 * (strength + 1);
         mc.level.addParticle(ParticleTypes.SPLASH, at.x + Math.cos(a) * r * 0.7, at.y + 0.2, at.z + Math.sin(a) * r * 0.7, Math.cos(a) * push, 0.3 + 0.12 * strength, Math.sin(a) * push);
         if (i % 3 == 0) {
            mc.level.addParticle(ParticleTypes.BUBBLE_POP, at.x + Math.cos(a) * r * 0.5, at.y + 0.1, at.z + Math.sin(a) * r * 0.5, 0, 0.05, 0);
         }
      }
      double top = surface(mc.level, at.x, at.y + 1, at.z);
      for (int i = 0; i < 2 + strength && !Double.isNaN(top); i++) {
         ring(at.x, top, at.z, r * 0.6F + i * 0.3F, r * (1.8F + 0.7F * i), 0.9F, 20 + i * 7);
      }
      mc.level.playLocalSound(at.x, at.y, at.z, SoundEvents.FIRE_EXTINGUISH, SoundSource.PLAYERS, 0.5F + 0.2F * strength, 1.1F - 0.13F * strength, false);
      mc.level.playLocalSound(at.x, at.y, at.z, SoundEvents.GENERIC_SPLASH, SoundSource.PLAYERS, 0.3F + 0.15F * strength, 0.9F, false);
   }

   static void glow(double x, double y, double z, float from, float to, float power, int life, int rgb) {
      ring(x, y, z, from, to, power, life);
      RINGS.get(RINGS.size() - 1).rgb = rgb;
   }

   static void ring(double x, double y, double z, float from, float to, float power, int life) {
      if (RINGS.size() >= MOST) {
         RINGS.remove(0);
      }
      Ring r = new Ring();
      r.x = x;
      r.y = y;
      r.z = z;
      r.from = from;
      r.to = to;
      r.power = power;
      r.life = life;
      RINGS.add(r);
   }

   private static void foam(double x, double y, double z, double vx, double vz, float size, float power, int life) {
      ring(x, y, z, size * 0.5F, size, power, life);
      Ring r = RINGS.get(RINGS.size() - 1);
      r.vx = vx;
      r.vz = vz;
   }

   static void tick(Minecraft mc) {
      RINGS.removeIf(r -> ++r.age >= r.life);
      for (Ring r : RINGS) {
         r.x += r.vx;
         r.z += r.vz;
         r.vx *= 0.93;
         r.vz *= 0.93;
      }
      var dice = mc.level.random;
      for (Player p : mc.level.players()) {
         if (!FlightController.flying(p) || p.distanceToSqr(mc.player) > 4096) {
            continue;
         }
         double top = surface(mc.level, p.getX(), p.getY(), p.getZ());
         if (Double.isNaN(top)) {
            continue;
         }
         float high = (float)Math.max(0, p.getY() - top), near = 1 - high / REACH;
         if (near <= 0) {
            continue;
         }
         double dx = p.getX() - p.xo, dz = p.getZ() - p.zo, pace = Math.sqrt(dx * dx + dz * dz);
         float power = near * near;
         int n = pace > 0.25 ? Math.min(4, 1 + (int)(pace / 0.7)) : p.tickCount % 5 == 0 ? 1 : 0;
         for (int i = 0; i < n; i++) {
            double k = i / (double)n, x = p.getX() - dx * k + dice.nextGaussian() * 0.12, z = p.getZ() - dz * k + dice.nextGaussian() * 0.12;
            ring(x, top, z, 0.25F, 1.3F + 2.4F * power, 0.35F + 0.65F * power, 24 + (int)(10 * power));
         }
         if (high < 3.6F) {                                 // low enough to dig in: spray out to all sides, a trail of mist at speed
            float dig = 1 - high / 3.6F;
            if (pace > 0.35) {                              // at speed: the water splits into a V, with a curtain of spray down each side
               double fx = dx / pace, fz = dz / pace, side = 0.1 + Math.min(0.16, pace * 0.09);
               int steps = Math.min(5, 1 + (int)(pace / 0.45));
               for (int i = 0; i < steps; i++) {
                  double k = i / (double)steps, x = p.getX() - dx * k, z = p.getZ() - dz * k;
                  for (int s = -1; s <= 1; s += 2) {
                     double ox = -fz * s, oz = fx * s, lift = 0.16 + 0.3 * dig + dice.nextDouble() * 0.12;
                     if (dice.nextInt(steps) == 0) {              // uneven, or the rings line up like a spring
                        foam(x + ox * (0.4 + dice.nextDouble() * 0.5), top + 0.01, z + oz * (0.4 + dice.nextDouble() * 0.5), ox * side * 1.3, oz * side * 1.3, (0.7F + 0.7F * dig) * (0.7F + dice.nextFloat() * 0.9F), 0.8F + 0.5F * dig, 32 + dice.nextInt(20));
                     }
                     mc.level.addParticle(ParticleTypes.SPLASH, x + ox * 0.5, top + 0.1, z + oz * 0.5, ox * 0.35, lift, oz * 0.35);
                     Puffs.add(new Vec3(x + ox * 0.55, top + 0.12, z + oz * 0.55), new Vec3(ox * side * 1.1 + dx * 0.08, 0.07 + 0.16 * dig + Math.min(0.1, pace * 0.05), oz * side * 1.1 + dz * 0.08), 0.012F, 0.2F, 0.75F, 20, 0, 1, 0.42F * dig + 0.14F);
                  }
               }
            } else if (p.tickCount % 10 == 0) {             // hovering: the jets press a bowl into it and a crown of drops jumps off the rim
               for (int i = 0; i < 16; i++) {
                  double a = i / 16.0 * Math.PI * 2;
                  mc.level.addParticle(ParticleTypes.SPLASH, p.getX() + Math.cos(a) * 1.1, top + 0.1, p.getZ() + Math.sin(a) * 1.1, Math.cos(a) * 0.25, 0.25 + 0.2 * dig, Math.sin(a) * 0.25);
               }
               ring(p.getX(), top, p.getZ(), 0.6F, 5.5F, 0.8F, 40);
            }
            for (int i = 0; i < 2 + 7 * dig; i++) {
               double a = dice.nextDouble() * Math.PI * 2, r = 0.3 + dice.nextDouble() * 0.5;
               mc.level.addParticle(ParticleTypes.SPLASH, p.getX() + Math.cos(a) * r, top + 0.1, p.getZ() + Math.sin(a) * r, Math.cos(a) * 0.3, 0.2 + 0.3 * dig, Math.sin(a) * 0.3);
            }
            if (p.tickCount % 2 == 0) {
               double a = dice.nextDouble() * Math.PI * 2;
               Vec3 out = new Vec3(Math.cos(a) * 0.13 - dx * 0.25, 0.05 + 0.09 * dig + Math.min(0.12, pace * 0.08), Math.sin(a) * 0.13 - dz * 0.25);
               Puffs.add(new Vec3(p.getX() + Math.cos(a) * 0.5, top + 0.15, p.getZ() + Math.sin(a) * 0.5), out, 0.02F, 0.22F, 0.75F, 18, 0, 1, 0.3F * dig + 0.08F);
            }
            if (p.tickCount % 9 == 0) {
               mc.level.playLocalSound(p.getX(), top, p.getZ(), SoundEvents.PLAYER_SPLASH, SoundSource.PLAYERS, 0.1F + 0.16F * dig, 1.1F + dice.nextFloat() * 0.3F, false);
            }
         }
      }
   }

   static void render(MultiBufferSource.BufferSource buffers, Vec3 cam, float partial) {
      var level = Minecraft.getInstance().level;
      if (RINGS.isEmpty() || level == null) {
         return;
      }
      VertexConsumer vc = Flames.twice(buffers).getBuffer(Flames.coat());
      float day = Lamps.day(level);
      Flames.lamp = dev.skyforge.client.gfx.Gfx.shaderPack() ? 0xF00000 : 0xF000F0;
      for (Ring r : RINGS) {
         if (r.rgb >= 0) {
            continue;
         }
         float t = (r.age + partial) / r.life; double rx = r.x + r.vx * partial, rz = r.z + r.vz * partial;
         float size = Mth.lerp(1 - (1 - t) * (1 - t), r.from, r.to), fade = (1 - t) * Math.min(1, t * 6);
         int lit = (int)(Mth.lerp(day, 95, 235));
         Flames.flat(vc, rx - cam.x, r.y + 0.03 - cam.y, rz - cam.z, size, (lit * 9 / 10) << 16 | lit << 8 | Math.min(255, lit + 18), fade * r.power * 0.85F);
      }
      Flames.lamp = 0xF000F0;
      buffers.endBatch(Flames.coat());
      vc = Flames.twice(buffers).getBuffer(Flames.gleam());
      for (Ring r : RINGS) {
         if (r.rgb >= 0) {
            float t = (r.age + partial) / r.life, size = Mth.lerp(1 - (1 - t) * (1 - t), r.from, r.to), fade = (1 - t) * Math.min(1, t * 5) * r.power * Flames.light();
            Flames.flat(vc, r.x - cam.x, r.y + 0.03 - cam.y, r.z - cam.z, size, r.rgb, fade);
            Flames.flat(vc, r.x - cam.x, r.y + 0.035 - cam.y, r.z - cam.z, size * 0.94F, 0xFFFFFF, fade * 0.35F);
         }
      }
      buffers.endBatch(Flames.gleam());
   }
}
