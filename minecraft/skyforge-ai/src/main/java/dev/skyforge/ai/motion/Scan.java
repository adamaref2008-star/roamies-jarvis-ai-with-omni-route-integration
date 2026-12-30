package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.mixin.Scanning;
import dev.skyforge.client.Draw;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/** The scan: a ring of light that runs out over the ground, and frames that close on whatever it passes. */
final class Scan {
   private static final int AGAIN = 80, REACH = 48, SPOKES = 96;
   private static final float PACE = 1.5F;
   private static boolean on;
   private static int since, off = 100;
   private static Vec3 centre = Vec3.ZERO;
   /** Who has been found, and how many ticks ago. */
   private static final Map<LivingEntity, Integer> FOUND = new HashMap<>();
   private static final float[] GROUND = new float[SPOKES];

   private Scan() {
   }

   static void clear() {
      on = false;
      off = 100;
      FOUND.clear();
   }

   static void tick(Minecraft mc) {
      LocalPlayer p = mc.player;
      boolean now = Scanning.ai$scanning() && SuitHelper.worn(p, EquipmentSlot.HEAD) != null && SuitHelper.powered(p);
      if (now != on) {
         on = now;
         since = 0;
         off = 0;
         centre = p.position();
         if (on) {
            FOUND.clear();
            Motion.of(p).touch = Motion.TOUCH;
         }
         Motion.sound(p, ModContent.VISOR.get(), 0.7F, on ? 1.6F : 0.8F);
      }
      off++;
      if (!on) {
         if (off > 12) {
            FOUND.clear();
         }
         return;
      }
      if (since++ % AGAIN == 0) {
         centre = p.position();
         Motion.sound(p, ModContent.LOCK.get(), 0.35F, 0.6F);
      }
      float r = radius(0);
      FOUND.replaceAll((e, t) -> t + 1);
      FOUND.keySet().removeIf(e -> !e.isAlive() || e.isRemoved() || e.distanceToSqr(p) > (REACH + 8) * (REACH + 8));
      if (r <= REACH) {
         List<LivingEntity> near = p.level().getEntitiesOfClass(LivingEntity.class, new AABB(centre, centre).inflate(r), e -> e != p && e.isAlive() && !(e instanceof ArmorStand));
         for (LivingEntity e : near) {
            if (FOUND.size() < 40 && !FOUND.containsKey(e) && e.position().distanceTo(centre) <= r) {
               FOUND.put(e, 0);
               if (e instanceof Monster) {
                  Motion.sound(p, ModContent.LOCK.get(), 0.25F, 1.4F);
               }
            }
         }
         for (int i = 0; i < SPOKES; i++) {
            GROUND[i] = ground(mc, i, r);
         }
      }
   }

   private static float radius(float partial) {
      return ((since - 1) % AGAIN + partial) * PACE;
   }

   /** The height of the land under one point of the ring, or the user's own level when they are under cover. */
   private static float ground(Minecraft mc, int i, float r) {
      double a = i * Math.PI * 2 / SPOKES;
      int x = Mth.floor(centre.x + Math.cos(a) * r), z = Mth.floor(centre.z + Math.sin(a) * r);
      int top = mc.level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
      return Math.abs(top - centre.y) > 24 ? (float)centre.y : top;
   }

   static void render(VertexConsumer vc, PoseStack pose, Vec3 cam, float partial, Minecraft mc) {
      if (on && since > 0) {
         float r = radius(partial);
         if (r < REACH) {
            float fade = Math.min(1, (REACH - r) / 12) * Math.min(1, r / 2);
            Vec3 last = null;
            for (int i = 0; i <= SPOKES; i++) {
               double a = i * Math.PI * 2 / SPOKES;
               Vec3 at = new Vec3(centre.x + Math.cos(a) * r - cam.x, GROUND[i % SPOKES] + 0.06 - cam.y, centre.z + Math.sin(a) * r - cam.z);
               if (last != null) {
                  Draw.beam(vc, pose, last, at, 0.07F, 0x58E8FF, 0.8F * fade);
                  // a low curtain above it, and a shorter echo inside
                  for (int k = 1; k <= 3; k++) {
                     Vec3 lift = new Vec3(0, k * 0.4, 0);
                     Draw.beam(vc, pose, last.add(lift), at.add(lift), 0.14F, 0x2A9CFF, 0.2F * fade * (4 - k) / 3);
                  }
               }
               if (i % 4 == 0) {
                  Draw.beam(vc, pose, at, at.add(0, 2.2, 0), 0.02F, 0xA8F4FF, 0.55F * fade);
                  Draw.beam(vc, pose, at, at.add(Math.cos(a) * -2.4, 0.02, Math.sin(a) * -2.4), 0.025F, 0x58E8FF, 0.35F * fade);
               }
               last = at;
            }
         }
      }
      float leave = on ? 1 : Math.max(0, 1 - (off + partial) / 10);
      if (leave > 0) {
         FOUND.forEach((e, age) -> frame(vc, pose, e, age + partial, leave, cam, partial));
      }
   }

   /** Corner brackets that snap shut on someone, and a plane of light that reads them head to foot. */
   private static void frame(VertexConsumer vc, PoseStack pose, LivingEntity e, float age, float alpha, Vec3 cam, float partial) {
      float k = Math.min(1, age / 9), shut = 1 - (1 - k) * (1 - k) * (1 - k), size = Mth.lerp(shut, 2.3F, 1.12F);
      int rgb = e instanceof Monster ? 0xFF5A40 : 0x62FFB0;
      Vec3 at = e.getPosition(partial).subtract(cam);
      float w = e.getBbWidth() * 0.5F * size + 0.06F, h = e.getBbHeight() * size, low = (e.getBbHeight() - h) / 2, arm = Math.min(w, h) * 0.45F;
      pose.pushPose();
      pose.translate(at.x, at.y + low, at.z);
      pose.mulPose(com.mojang.math.Axis.YP.rotationDegrees((1 - shut) * 120));
      float show = alpha * (0.35F + 0.65F * shut) * (age < 30 ? 1 : 0.6F);
      List<Vec3> corners = new ArrayList<>();
      for (int i = 0; i < 8; i++) {
         corners.add(new Vec3((i & 1) == 0 ? -w : w, (i & 2) == 0 ? 0 : h, (i & 4) == 0 ? -w : w));
      }
      for (Vec3 c : corners) {
         Draw.beam(vc, pose, c, c.add(-Math.signum(c.x) * arm, 0, 0), 0.014F, rgb, show);
         Draw.beam(vc, pose, c, c.add(0, c.y == 0 ? arm : -arm, 0), 0.014F, rgb, show);
         Draw.beam(vc, pose, c, c.add(0, 0, -Math.signum(c.z) * arm), 0.014F, rgb, show);
      }
      if (age > 6 && age < 46) {
         float t = (age - 6) / 40, y = h * (0.5F + 0.5F * Mth.cos(t * Mth.TWO_PI * 1.5F));
         pose.translate(0, y, 0);
         pose.mulPose(com.mojang.math.Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, 0, w * 1.35F, 4, Mth.PI / 4, 1, rgb, alpha * 0.2F);
         Draw.ring(vc, pose, w * 1.28F, w * 1.38F, 4, Mth.PI / 4, 1, 0xFFFFFF, alpha * 0.7F);
      }
      pose.popPose();
   }

   /** The helmet's side of it: a line sweeping the glass, then the count. */
   static void hud(GuiGraphics g, DeltaTracker delta) {
      Minecraft mc = Minecraft.getInstance();
      if (!on || since == 0 || mc.player == null || mc.options.hideGui) {
         return;
      }
      float r = radius(delta.getGameTimeDeltaPartialTick(false));
      int w = g.guiWidth(), h = g.guiHeight(), cx = w / 2, y = h / 4 + 20;
      if (since <= AGAIN && r < 27) {
         int line = (int)(h * r / 27);
         g.fillGradient(0, Math.max(0, line - 46), w, line, 0x0058E8FF, 0x3458E8FF);
         g.fill(0, line, w, line + 1, 0xC0A8F4FF);
      }
      if (r > REACH + 14) {
         return;
      }
      boolean done = r >= REACH;
      long hostile = FOUND.keySet().stream().filter(e -> e instanceof Monster).count();
      String text = done ? FOUND.size() + (FOUND.size() == 1 ? " LIFE SIGN" : " LIFE SIGNS") + (hostile > 0 ? "  " + hostile + " HOSTILE" : "") : "SCANNING  " + (int)r + "M";
      int half = 54, full = (int)(half * 2 * Math.min(1, r / REACH));
      g.drawCenteredString(mc.font, text, cx, y, done && hostile > 0 ? 0xFFFF7A60 : 0xFFA8F4FF);
      g.fill(cx - half, y + 12, cx + half, y + 13, 0x4058E8FF);
      g.fill(cx - half, y + 12, cx - half + full, y + 13, 0xFF58E8FF);
      for (int s = -1; s <= 1; s += 2) {
         int x = cx + s * (half + 8);
         g.fill(x, y - 2, x + 1, y + 14, 0xA058E8FF);
         g.fill(s < 0 ? x : x - 4, y - 2, s < 0 ? x + 5 : x + 1, y - 1, 0xA058E8FF);
         g.fill(s < 0 ? x : x - 4, y + 13, s < 0 ? x + 5 : x + 1, y + 14, 0xA058E8FF);
      }
   }
}
