package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Camera;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** The three guns that leave the arm: they come off one after the other, circle their owner at rest, and line up beside them to fire. */
final class Hover {
   private Hover() {
   }

   /** Which of the three a shot came from. */
   static int which(LivingEntity e, BeamPayload b) {
      int best = 0;
      for (int i = 1; i < 3; i++) {
         if (Guns.hover(e, i, 1).distanceToSqr(b.from()) < Guns.hover(e, best, 1).distanceToSqr(b.from())) {
            best = i;
         }
      }
      return best;
   }

   private static float smooth(float k) {
      k = Mth.clamp(k, 0, 1);
      return k * k * (3 - 2 * k);
   }

   static void draw(PoseStack pose, MultiBufferSource.BufferSource buffers, Camera cam, float partial) {
      Minecraft mc = Minecraft.getInstance();
      for (Player p : mc.level.players()) {
         Arsenal a = Arsenal.of(p);
         if (a.form != Gun.FLOAT || p.isInvisible() || p.distanceToSqr(cam.getPosition()) > 64 * 64) {
            continue;
         }
         Mech.Paint paint = Mech.paint(p);
         float time = p.tickCount + partial, turn = Mth.lerp(partial, a.turnOld, a.turn), yaw = p.getViewYRot(partial), pitch = p.getViewXRot(partial), busy = Mth.clamp(Mth.lerp(partial, a.chargeOld, a.charge) * 2.2F + Math.max(0, 1 - a.sinceShot / 14F), 0, 1);
         boolean own = p == mc.player && mc.options.getCameraType().isFirstPerson();
         Vec3 arm = p.getEyePosition(partial).add(Vec3.directionFromRotation(0, yaw + (SuitHelper.leftHanded(p) ? -90 : 90)).scale(0.36)).add(0, -0.55, 0).add(Vec3.directionFromRotation(0, yaw).scale(0.3));
         int light = mc.getEntityRenderDispatcher().getPackedLightCoords(p, partial);
         for (int round = 0; round < 2; round++) {
            Mech m = new Mech(pose, buffers, light, round == 1);
            for (int i = 0; i < 3; i++) {
               float off = smooth(turn * 1.9F - 0.25F - i * 0.22F);
               if (off <= 0) {
                  continue;
               }
               // at rest they go round and round, each a little higher or lower than the last
               float circle = time * 0.045F + i * Mth.TWO_PI / 3;
               Vec3 rest = p.getEyePosition(partial).add(Mth.cos(circle) * 1.15, 0.05 + 0.18 * Mth.sin(time * 0.07F + i * 2), Mth.sin(circle) * 1.15), post = Guns.hover(p, i, partial).add(0, 0.03 * Mth.sin(time * 0.13F + i), 0);
               Vec3 at = arm.lerp(rest.lerp(post, smooth(busy)), off).add(0, Mth.sin(off * Mth.PI) * 0.35, 0).subtract(cam.getPosition());
               pose.pushPose();
               pose.translate(at.x, at.y, at.z);
               pose.mulPose(Axis.YP.rotationDegrees(-yaw));
               pose.mulPose(Axis.XP.rotationDegrees(Mth.lerp(busy, 12, pitch) + 90));            // the muzzle runs along y
               pose.mulPose(Axis.YP.rotation((1 - off) * 5 + (i == 0 ? 0.35F : i == 1 ? -0.35F : 0)));
               float size = (own ? 0.8F : 1.1F) * (0.35F + 0.65F * off);
               pose.scale(size, size, size);
               new Guts(m, pose, a.now(paint, partial, time), time).hover(i, off);
               pose.popPose();
            }
         }
         buffers.endBatch();
      }
   }

   /** In the menu: the three of them round the empty case. */
   static void show(Mech m, Arsenal a, Mech.Paint paint, float partial, float time) {
      float turn = Mth.lerp(partial, a.turnOld, a.turn);
      for (int i = 0; i < 3; i++) {
         float off = smooth(turn * 1.9F - 0.25F - i * 0.22F), x = (i - 1) * 0.36F;
         if (off > 0) {
            m.pose().pushPose();
            m.pose().translate(x * off, 0.42F + 0.02F * Mth.sin(time * 0.1F + i), -0.2F - 0.24F * off * (i == 1 ? 1.3F : 0.8F));
            new Guts(m, m.pose(), a.now(paint, partial, time), time).hover(i, off);
            m.pose().popPose();
         }
      }
   }
}
