package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.house.Builder;
import dev.skyforge.net.BeamPayload;
import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * Blocks put down by the nano suit are grown, not placed: a swarm leaves the glove, plates crawl over the empty space from the bottom up,
 * and once the block is there they let go again. Taking a block away is the same thing backwards.
 */
final class Nanites {
   private static final int GROW = 9, SHED = 9, HOME = 13, MOST = 90;
   private static final Map<BlockPos, Site> SITES = new LinkedHashMap<>();

   private static final class Site {
      Vec3 hand;
      BlockState first;
      float hx, hy, hz;                             // half the block's size, in pixels
      double x, y, z;
      Mech.Paint paint;
      boolean away;
      int age, done = -1, seed;
   }

   private Nanites() {
   }

   static void clear() {
      SITES.clear();
   }

   static boolean ours(BeamPayload b) {
      return b.color() == Builder.GROW || b.color() == Builder.TAKE;
   }

   static void begin(BeamPayload b) {
      Minecraft mc = Minecraft.getInstance();
      BlockPos at = BlockPos.containing(b.to());
      if (mc.player == null || mc.player.position().distanceToSqr(b.to()) > 64 * 64) {
         return;
      }
      if (SITES.size() >= MOST) {
         SITES.remove(SITES.keySet().iterator().next());
      }
      Site s = new Site();
      s.hand = b.from();
      s.first = mc.level.getBlockState(at);
      int size = (int)b.width();                    // seventeen steps each way, packed into one number
      s.hx = size % 17 / 2F;
      s.hy = size / 17 % 17 / 2F;
      s.hz = size / 289 % 17 / 2F;
      s.x = b.to().x;
      s.y = b.to().y;
      s.z = b.to().z;
      s.away = b.color() == Builder.TAKE;
      s.seed = at.hashCode();
      Player who = mc.level.getNearestPlayer(b.from().x, b.from().y, b.from().z, 6, false);
      s.paint = who == null ? new Mech.Paint(Mech.STEEL, Mech.DARK, 0xFF70E8FF) : Mech.paint(who);
      SITES.put(at, s);
   }

   static void tick(Minecraft mc) {
      SITES.entrySet().removeIf(k -> {
         Site s = k.getValue();
         s.age++;
         if (s.away) {
            return s.age > HOME;
         }
         if (s.done < 0) {
            BlockState now = mc.level.getBlockState(k.getKey());
            if (s.age >= GROW && now != s.first && !now.isAir() || s.age > 70) {
               s.done = s.age;
            }
            return false;
         }
         return s.age - s.done > SHED;
      });
   }

   private static float dice(int seed) {
      return Mth.frac(Mth.sin((seed & 0xFFFF) * 12.9898F) * 43758.547F);
   }

   static void render(MultiBufferSource.BufferSource buffers, Vec3 cam, Frustum view, float partial) {
      if (SITES.isEmpty()) {
         return;
      }
      Minecraft mc = Minecraft.getInstance();
      PoseStack pose = new PoseStack();
      for (boolean lamps : new boolean[]{false, true}) {
         for (var k : SITES.entrySet()) {
            Site s = k.getValue();
            if (!view.isVisible(new AABB(k.getKey()).inflate(0.4).minmax(new AABB(s.hand, s.hand)))) {
               continue;
            }
            Mech m = new Mech(pose, buffers, LevelRenderer.getLightColor(mc.level, k.getKey().above()), lamps);
            pose.pushPose();
            pose.translate(s.x - cam.x, s.y - cam.y, s.z - cam.z);
            Vec3 hand = s.hand.subtract(s.x, s.y, s.z).scale(16);
            if (s.away) {
               home(m, pose, s, hand, partial);
            } else {
               swarm(m, pose, s, hand, partial);
               shell(m, pose, s, mc, k.getKey(), partial);
            }
            pose.popPose();
         }
         buffers.endLastBatch();
      }
   }

   /** A plate or a grain, turning as it goes. */
   private static void bit(Mech m, PoseStack pose, float x, float y, float z, float size, float turn, int argb, int glow, float bright) {
      pose.pushPose();
      pose.translate(x / 16, y / 16, z / 16);
      pose.mulPose(Axis.YP.rotation(turn));
      pose.mulPose(Axis.XP.rotation(turn * 0.7F));
      m.box(-size, -size, -size, size, size, size, 1, argb);
      m.lamp(-size * 0.6F, size * 0.7F, -size * 0.6F, size * 0.6F, size * 1.15F, size * 0.6F, glow, bright);
      pose.popPose();
   }

   private static int coat(Site s, float roll) {
      return roll > 0.8F ? s.paint.trim() : roll > 0.45F ? s.paint.main() : Mech.DARK;
   }

   /** The way over: out of the glove in one rope that twists, opens up and comes down on the block. */
   private static void swarm(Mech m, PoseStack pose, Site s, Vec3 hand, float partial) {
      float t = s.age + partial;
      if (t > GROW + 5) {
         return;
      }
      int n = SITES.size() > 36 ? 5 : 12;
      Vec3 way = hand.scale(-1).normalize(), side = way.cross(Math.abs(way.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = way.cross(side);
      for (int i = 0; i < n; i++) {
         float k = (t - i * 0.45F) / 7F;
         if (k <= 0 || k >= 1) {
            continue;
         }
         float e = k * k * (3 - 2 * k), a = k * 7 + i * 2.4F, r = (1.2F + 9 * k * (1 - k) * 2) * (0.6F + 0.8F * dice(s.seed + i));
         Vec3 at = hand.scale(1 - e).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r + 14 * k * (1 - k)));
         bit(m, pose, (float)at.x, (float)at.y, (float)at.z, 0.55F + 0.55F * dice(s.seed + i * 7), a, coat(s, dice(s.seed + i * 3)), s.paint.glow(), 1);
      }
   }

   private static void shell(Mech m, PoseStack pose, Site s, Minecraft mc, BlockPos at, float partial) {
      float in = Mth.clamp((s.age + partial) / GROW, 0, 1), out = s.done < 0 ? 0 : Mth.clamp((s.age - s.done + partial) / SHED, 0, 1), time = s.age + partial;
      for (Direction d : Direction.values()) {
         if (SITES.size() > 24 && mc.level.getBlockState(at.relative(d)).isSolidRender(mc.level, at.relative(d))) {
            continue;                              // a face nobody can see
         }
         boolean flat = d.getAxis().isVertical();
         float half = d.getAxis() == Direction.Axis.X ? s.hx : flat ? s.hy : s.hz, across = d.getAxis() == Direction.Axis.X ? s.hz : s.hx, tall = flat ? s.hz : s.hy;
         int cols = Math.max(1, Math.round(across / 2)), rows = Math.max(1, Math.round(tall / 2));
         float w = across / cols, h = tall / rows;
         pose.pushPose();
         pose.mulPose(d.getRotation());               // y now points out of the face
         for (int c = 0; c < cols; c++) {
            for (int r = 0; r < rows; r++) {
               float x = -across + w * (2 * c + 1), z = -tall + h * (2 * r + 1), roll = dice(s.seed + d.ordinal() * 97 + c * 13 + r * 31);
               float high = d == Direction.DOWN ? 0 : d == Direction.UP ? 0.85F : (z * (upright(d)) / Math.max(1, tall) + 1) / 2 * 0.8F;
               float on = Mth.clamp((in * 1.75F - high * 0.95F - roll * 0.3F) / 0.45F, 0, 1), off = Mth.clamp((out * 1.7F - high * 0.75F - roll * 0.35F) / 0.55F, 0, 1);
               float size = back(on) * (1 - off * off);
               if (size <= 0.02F) {
                  continue;
               }
               float far = (1 - on) * (1 - on) * 5 + off * off * 7, crawl = (1 - on) * (roll - 0.5F) * 6, lift = 0.12F * Mth.sin(time * 0.7F + roll * 6);
               float y = half + 0.1F + far + lift;
               pose.pushPose();
               pose.translate((x + crawl) / 16, y / 16, (z - crawl) / 16);
               pose.mulPose(Axis.YP.rotation((1 - on) * 2.4F * (roll - 0.5F)));
               pose.mulPose(Axis.XP.rotation(off * 2.2F * (roll - 0.3F) + (1 - on) * 1.2F));
               float a = w * 0.95F * size, b = h * 0.95F * size;
               m.box(-a, -0.1F, -b, a, 0.55F, b, 0.8F, coat(s, roll));
               // the seam between plates lights up as each one locks, and once more as it lets go
               float lock = Math.max(on < 1 ? on : Math.max(0, 1 - (in >= 1 ? time - GROW : 0) * 0.25F), off > 0 ? 1 - off : 0);
               m.lamp(-a * 1.04F, -0.12F, -b * 1.04F, a * 1.04F, 0.06F, b * 1.04F, s.paint.glow(), 0.25F + 0.75F * lock);
               if (roll > 0.72F) {
                  m.lamp(-a * 0.3F, 0.5F, -b * 0.3F, a * 0.3F, 0.68F, b * 0.3F, s.paint.glow(), 0.5F + 0.5F * Mth.sin(time * 0.9F + roll * 20));
               }
               pose.popPose();
            }
         }
         pose.popPose();
      }
   }

   /** Which way up a side's own z runs once it has been turned to face out. */
   private static int upright(Direction d) {
      return new org.joml.Vector3f(0, 0, 1).rotate(d.getRotation()).y > 0 ? 1 : -1;
   }

   private static float back(float t) {
      float b = t - 1;
      return t <= 0 ? 0 : 1 + 1.9F * b * b * b + 0.9F * b * b;
   }

   /** A block taken apart: it stands there as grains for a moment, then runs back into the glove. */
   private static void home(Mech m, PoseStack pose, Site s, Vec3 hand, float partial) {
      float t = s.age + partial;
      int n = SITES.size() > 36 ? 2 : 3;
      for (int i = 0; i < n * n * n; i++) {
         int cx = i % n, cy = i / n % n, cz = i / n / n;
         float roll = dice(s.seed + i * 17), k = Mth.clamp((t - 0.5F - (n - 1 - cy) * 1.1F - roll * 2.5F) / 7, 0, 1), e = k * k * (2 - k);
         if (k >= 1) {
            continue;
         }
         float step = 16F / n, x = (cx + 0.5F) * step - 8, y = (cy + 0.5F) * step - 8, z = (cz + 0.5F) * step - 8, swirl = Mth.sin(k * Mth.PI) * 5, a = k * 6 + i;
         bit(m, pose, Mth.lerp(e, x, (float)hand.x) + Mth.cos(a) * swirl, Mth.lerp(e, y, (float)hand.y) + swirl, Mth.lerp(e, z, (float)hand.z) + Mth.sin(a) * swirl,
            step * 0.46F * (1 - 0.8F * Math.min(1, k * 2.2F)) * Math.min(1, (1 - k) * 4), k * 5 * (roll - 0.3F), coat(s, roll), s.paint.glow(), 0.4F + 0.6F * k);
      }
   }

   // ── on the suit itself ──

   /** Grains circling a working palm, always feeding the next block. */
   static void palm(Mech m, PoseStack pose, Mech.Paint paint, float time, float much) {
      for (int i = 0; i < 16; i++) {
         float roll = dice(i * 11 + 5), k = Mth.frac(time * (0.035F + 0.02F * roll) + roll), a = i * 2.4F + time * 0.22F, r = (1 - k) * 4.6F + 0.8F;
         bit(m, pose, Mth.cos(a) * r, 5 + 8 * k, Mth.sin(a) * r, (0.3F + 0.4F * roll) * much * Mth.sin(k * Mth.PI), a, roll > 0.6F ? paint.trim() : paint.main(), paint.glow(), 1);
      }
   }

   /**
    * A weapon coming out of the arm, or going back in: plates run down from the shoulder, stand up round the edge where it is being built, and lie
    * down flat behind it. {@code t} is how far along it is, {@code far} its end in pixels, {@code r} how thick the arm is there.
    */
   static void sleeve(Mech m, PoseStack pose, Mech.Paint paint, float t, float far, float r, float time) {
      float front = Mth.lerp(t, -2, far + 5);
      int rings = Math.round(far / 1.5F);
      for (int i = 0; i < rings; i++) {
         float y = i * 1.5F, late = front - y;
         if (late < 0 || late > 9) {
            continue;
         }
         float up = Mth.sin(Mth.clamp(late / 9, 0, 1) * Mth.PI), thin = y > 11 ? 0.55F : 1;
         for (int c = 0; c < 8; c++) {
            float roll = dice(i * 8 + c), a = (c + (i % 2) * 0.5F) * Mth.PI / 4 + (1 - Math.min(1, late / 3)) * 0.9F;
            pose.pushPose();
            pose.mulPose(Axis.YP.rotation(a));
            pose.translate(0, y / 16, (r * thin + 0.2F + up * (0.7F + 1.9F * roll)) / 16);
            pose.mulPose(Axis.XP.rotation(up * (0.5F + roll)));
            float s = 0.95F * Math.min(1, up * 1.6F);
            m.box(-s, -s * 0.9F, -0.22F, s, s * 0.9F, 0.22F, 0.8F, roll > 0.75F ? paint.trim() : roll < 0.25F ? Mech.DARK : paint.main());
            m.lamp(-s, -s, -0.1F, s, -s * 0.75F, 0.3F, paint.glow(), up * (late < 3 ? 1 : 0.35F));
            pose.popPose();
         }
      }
      for (int i = 0; i < 18; i++) {                  // loose ones, still catching up with the edge
         float roll = dice(i * 5 + 2), k = Mth.frac(time * 0.09F + roll), a = i * 2.4F - time * 0.4F, y = front - 8 + 8 * k;
         if (y > 0 && y < far) {
            float o = r + 0.8F + (1 - k) * 3.5F * roll;
            bit(m, pose, Mth.cos(a) * o, y, Mth.sin(a) * o, (0.25F + 0.35F * roll) * Mth.sin(k * Mth.PI), a, paint.main(), paint.glow(), 1);
         }
      }
   }

   /** The shield: six-sided rows of plates spreading from the wrist. The pen stands at its middle, facing out along -z. */
   static void disc(Mech m, PoseStack pose, Mech.Paint paint, float t, float wide) {
      for (int q = -4; q <= 4; q++) {
         for (int r = -4; r <= 4; r++) {
            float x = (q + r * 0.5F) * 2.6F, y = r * 2.25F, d = Mth.sqrt(x * x + y * y), roll = dice(q * 31 + r * 7 + 400);
            if (d > wide) {
               continue;
            }
            float k = t * 1.6F - d / wide * 0.75F - roll * 0.12F, up = k <= 0 || k >= 0.85F ? 0 : Mth.sin(k / 0.85F * Mth.PI);
            if (up <= 0) {
               continue;
            }
            pose.pushPose();
            pose.translate(x / 16, y / 16, -(0.8F + 2.6F * up) / 16);
            pose.mulPose(Axis.XP.rotation((1 - up) * 1.6F));
            float s = 1.2F * up;
            m.box(-s, -s, -0.25F, s, s, 0.25F, 0.75F, roll > 0.75F ? paint.trim() : roll < 0.2F ? Mech.DARK : paint.main());
            m.lamp(-s * 1.05F, -s * 1.05F, -0.05F, s * 1.05F, -s * 0.8F, 0.3F, paint.glow(), up);
            pose.popPose();
         }
      }
   }

   /** The blaster waking up: four petals open round the palm, wider with every step of the charge. The pen stands at the palm, y along the arm. */
   static void petals(Mech m, PoseStack pose, Mech.Paint paint, float open, float charge, float time) {
      for (int i = 0; i < 6; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotation(i * Mth.PI / 3 + charge * charge * time * 0.35F));
         pose.translate(0, -1.6F / 16, (1.5F + 0.9F * open) / 16);
         pose.mulPose(Axis.XP.rotation(open * (0.35F + 0.75F * charge)));
         m.box(-0.75F, 0, -0.2F, 0.75F, 2.1F * open, 0.25F, 0.55F, i % 2 == 0 ? paint.main() : paint.trim());
         m.lamp(-0.18F, 0.2F, -0.32F, 0.18F, 1.8F * open, -0.12F, paint.glow(), open * (0.35F + 0.65F * charge));
         pose.popPose();
      }
      for (int i = 0; i < 12; i++) {
         float roll = dice(i * 3 + 9), k = Mth.frac(time * (0.05F + 0.06F * charge) + roll), a = i * 2.4F + time * 0.15F + k * 3, r = (1 - k) * (3 + 3 * charge);
         bit(m, pose, Mth.cos(a) * r, 1.5F - 4 * (1 - k), Mth.sin(a) * r, 0.32F * open * Mth.sin(k * Mth.PI), a, paint.main(), paint.glow(), 1);
      }
   }
}
