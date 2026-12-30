package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.gear.Running;
import dev.skyforge.client.Draw;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaternionf;

/** What only the flagship shows: light gathering in the chest seam, the beam out of it, and the ring it lands with. */
public final class Seam {
   private static final class State {
      float open, openOld, charge;
      int left, fast;
      boolean firing, air;
      Vec3 end;
   }

   private static final Map<Integer, State> ALL = new HashMap<>();

   private Seam() {
   }

   private static State of(LivingEntity e) {
      return ALL.computeIfAbsent(e.getId(), k -> new State());
   }

   static void clear() {
      ALL.clear();
   }

   static void lit(Player p, BeamPayload b) {
      State s = of(p);
      s.left = 3;
      s.firing = b.color() == Running.SUNBEAM;
      s.charge = s.firing ? 1 : Mth.clamp((b.width() - 0.05F) / 0.21F, 0, 1);
      s.end = b.to();
   }

   static float open(LivingEntity e, float partial) {
      State s = ALL.get(e.getId());
      return s == null ? 0 : Mth.lerp(partial, s.openOld, s.open);
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         Blueprint b = Forge.of(SuitHelper.active(p));
         if (b == null || !b.flagship) {
            ALL.remove(p.getId());
            continue;
         }
         State s = of(p);
         s.openOld = s.open;
         s.left = Math.max(0, s.left - 1);
         s.open += ((s.left > 0 ? 1 : 0) - s.open) * 0.35F;
         if (s.left == 0) {
            s.firing = false;
         }
         if (!p.onGround()) {
            s.air |= Running.airborne.test(p) || p.getDeltaMovement().y < -0.6;
            s.fast = p.getDeltaMovement().y < -0.35 ? 8 : Math.max(0, s.fast - 1);
         } else if (s.air) {
            s.air = false;
            land(mc, p, b, s.fast > 0);
         }
      }
   }

   private static void land(Minecraft mc, Player p, Blueprint b, boolean hard) {
      Vec3 at = p.position().add(0, 0.08, 0), up = new Vec3(0, 1, 0);
      int rgb = b.flame >= 0 ? b.flame : b.glow;
      Shots.ring(at, up, rgb, 0.4F, hard ? 5.5F : 2.6F, hard ? 14 : 10);
      Shots.ring(at.add(0, 0.12, 0), up, 0xFFFFFF, 0.2F, hard ? 3.2F : 1.5F, hard ? 10 : 7);
      var ground = p.getBlockStateOn();
      for (int i = 0; i < (hard ? 40 : 18); i++) {
         double a = Math.PI * 2 * i / (hard ? 40 : 18), v = hard ? 0.42 : 0.2;
         if (ground.getRenderShape() != RenderShape.INVISIBLE) {
            mc.level.addParticle(new BlockParticleOption(ParticleTypes.BLOCK, ground), at.x + Math.cos(a) * 0.7, at.y + 0.1, at.z + Math.sin(a) * 0.7, Math.cos(a) * v * 6, 0.25, Math.sin(a) * v * 6);
         }
         if (i % 2 == 0) {
            mc.level.addParticle(ParticleTypes.SMALL_FLAME, at.x + Math.cos(a) * 0.5, at.y + 0.05, at.z + Math.sin(a) * 0.5, Math.cos(a) * v * 0.6, 0.02, Math.sin(a) * v * 0.6);
         }
      }
      mc.level.playLocalSound(at.x, at.y, at.z, SoundEvents.HEAVY_CORE_PLACE, SoundSource.PLAYERS, hard ? 1 : 0.6F, hard ? 0.6F : 0.9F, false);
   }

   static void draw(VertexConsumer vc, PoseStack pose, float partial, float time, Vec3 cam, Quaternionf face) {
      Minecraft mc = Minecraft.getInstance();
      for (Player p : mc.level.players()) {
         State s = ALL.get(p.getId());
         if (s == null || s.left == 0 || s.end == null) {
            continue;
         }
         boolean own = p == mc.player && mc.options.getCameraType().isFirstPerson();
         Vec3 look = p.getViewVector(partial);
         Vec3 from = p.getPosition(partial).add(0, p.getBbHeight() * (own ? 0.5 : Running.airborne.test(p) ? 0.62 : 0.68), 0).add(look.scale(own ? 1.3 : 0.35)).subtract(cam);
         float k = s.charge, slim = own ? 0.4F : 1, beat = 1 + 0.12F * Mth.sin(time * 2.3F);
         // a tall narrow light, the shape of the seam it comes out of
         Vec3 tall = new Vec3(0, (0.16 + 0.2 * k) * slim, 0);
         Draw.beam(vc, pose, from.subtract(tall), from.add(tall), (0.05F + 0.07F * k * beat) * slim, Running.SUNBEAM, 0.7F);
         Draw.beam(vc, pose, from.subtract(tall), from.add(tall), (0.02F + 0.03F * k) * slim, 0xFFFFFF, 1);
         if (!s.firing) {
            for (int i = 0; i < 7; i++) {           // streaks drawn in from all round
               float t = (time * 0.09F + i / 7F) % 1, a = i * 2.4F + time * 0.05F, r = (1 - t) * 1.1F;
               Vec3 side = look.cross(new Vec3(0, 1, 0)).normalize(), out = side.scale(Math.cos(a) * r).add(0, Math.sin(a) * r, 0);
               Draw.beam(vc, pose, from.add(out), from.add(out.scale(0.72)), 0.012F, Running.SUNBEAM, t * (0.4F + 0.6F * k));
            }
            continue;
         }
         Vec3 end = s.end.subtract(cam), way = end.subtract(from), dir = way.normalize();
         double length = way.length();
         Vec3 side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = side.cross(dir);
         Draw.beam(vc, pose, from, end, 0.2F * beat * slim, Running.SUNBEAM, own ? 0.18F : 0.3F);
         Draw.beam(vc, pose, from, end, 0.11F * slim, 0xFFB878, own ? 0.5F : 0.75F);
         Draw.beam(vc, pose, from, end, 0.05F * slim, 0xFFFFFF, 1);
         // two copper strands, one above and one below, that cross again and again
         int n = (int)Math.min(36, length * 2);
         for (int half = -1; half <= 1; half += 2) {
            Vec3 last = null;
            for (int i = 0; i <= n; i++) {
               double d = length * i / Math.max(1, n), wide = 0.34 * Math.cos(d * 0.9 - time * 0.9) * half;
               Vec3 at = from.add(dir.scale(d)).add(up.scale(wide));
               if (last != null) {
                  Draw.beam(vc, pose, last, at, 0.028F * slim, 0xE0793A, 0.8F);
               }
               last = at;
            }
         }
         pose.pushPose();
         pose.translate(end.x, end.y, end.z);
         Draw.orb(vc, pose, 0.45F * beat, Running.SUNBEAM, 0.8F);
         Draw.orb(vc, pose, 0.2F, 0xFFFFFF, 1);
         pose.mulPose(face);
         float r = time * 0.12F % 1;
         Draw.ring(vc, pose, r * 1.3F, r * 1.3F + 0.06F, 24, 0, 1, Running.SUNBEAM, 1 - r);
         pose.popPose();
      }
   }
}
