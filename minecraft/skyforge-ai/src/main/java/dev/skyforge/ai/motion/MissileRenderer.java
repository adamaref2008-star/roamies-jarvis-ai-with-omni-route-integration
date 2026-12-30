package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.weapon.MissileEntity;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;

/** A small guided missile: tube, red nose, four fins, and a motor that lights a moment after it is thrown clear. */
final class MissileRenderer extends EntityRenderer<MissileEntity> {
   private static final ResourceLocation WHITE = ResourceLocation.withDefaultNamespace("textures/misc/white.png");
   static final int COLD = 2;

   MissileRenderer(EntityRendererProvider.Context c) {
      super(c);
   }

   @Override
   public boolean shouldRender(MissileEntity m, Frustum f, double x, double y, double z) {
      return true; // the flame and trail are far bigger than the box it is judged by
   }

   /** The little corkscrew each one flies around its true path. */
   static Vec3 weave(MissileEntity m, Vec3 dir, float age) {
      float wide = 0.24F * Mth.clamp((age - COLD) / 6, 0, 1), a = age * 0.55F + m.getId() * 1.7F;
      Vec3 side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = dir.cross(side);
      return side.scale(Mth.cos(a) * wide).add(up.scale(Mth.sin(a) * wide));
   }

   static Vec3 heading(MissileEntity m) {
      Vec3 v = m.getDeltaMovement();
      return v.lengthSqr() < 1.0E-4 ? new Vec3(0, 1, 0) : v.normalize();
   }

   @Override
   public void render(MissileEntity m, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light) {
      float age = m.tickCount + partial;
      Vec3 dir = heading(m), off = weave(m, dir, age);
      pose.pushPose();
      pose.translate(off.x, off.y + 0.12, off.z);
      pose.mulPose(Shapes.along(dir));
      pose.mulPose(Axis.YP.rotationDegrees(age * 19));
      // right in front of the eye it would fill the view: start small and dim, and grow as it leaves
      float near = Mth.clamp(((float)Math.sqrt(entityRenderDispatcher.distanceToSqr(m)) - 0.8F) / 5, 0, 1);
      float size = 1.25F * Mth.lerp(near, 0.35F, 1);
      pose.scale(size, size, size);
      VertexConsumer b = buffers.getBuffer(RenderType.entitySolid(WHITE));
      tube(pose, b, -0.36F, 0.075F, 0.24F, 0.075F, 0xD8DDE2, light);
      tube(pose, b, 0.24F, 0.075F, 0.30F, 0.066F, 0x30343A, light);
      tube(pose, b, 0.30F, 0.066F, 0.42F, 0.038F, 0xD2321E, light);
      tube(pose, b, 0.42F, 0.038F, 0.48F, 0.001F, 0xB02414, light);
      tube(pose, b, -0.02F, 0.078F, 0.03F, 0.078F, 0xF0B020, light);
      tube(pose, b, -0.44F, 0.068F, -0.36F, 0.05F, 0x24272C, light);
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 90 + 45));
         fin(pose, b, -0.38F, -0.12F, 0.075F, 0.2F, 0x3A4048, light);
         fin(pose, b, 0.12F, 0.22F, 0.075F, 0.13F, 0xD2321E, light);
         pose.popPose();
      }
      if (age > COLD && near > 0.05F) {
         float burn = Math.min(1, (age - COLD) / 2), pop = Math.max(0, 1 - (age - COLD) / 4);
         pose.translate(0, -0.42F, 0);
         pose.mulPose(Axis.XP.rotationDegrees(180));
         VertexConsumer f = Gfx.fire(buffers);
         for (int i = 0; i < 3; i++) {
            Draw.fire(f, pose, 0.1F, (1.15F + 0.35F * Mth.sin(age * 1.7F + i * 2)) * burn, Draw.OUTER, 0.6F * near, age * (1.1F + i * 0.2F), i * 2.1F + m.getId(), 0.9F);
         }
         Draw.fire(f, pose, 0.085F, 0.85F * burn, Draw.BODY, 0.9F * near, age * 1.5F, 1, 0.4F);
         Draw.fire(f, pose, 0.06F, 0.45F * burn, Draw.BASE, 1, age * 2, 4, 0.15F);
         VertexConsumer g = Gfx.energy(buffers);
         Draw.orb(g, pose, 0.2F + pop * 0.6F, 0xFF9A40, (0.55F + pop * 0.4F) * near);
         Draw.orb(g, pose, 0.08F + pop * 0.2F, 0xFFF4D8, 0.9F * near);
      }
      pose.popPose();
   }

   private static void tube(PoseStack pose, VertexConsumer b, float y0, float r0, float y1, float r1, int rgb, int light) {
      PoseStack.Pose at = pose.last();
      int n = 10;
      for (int i = 0; i < n; i++) {
         float a = i * Mth.TWO_PI / n, c = (i + 1) * Mth.TWO_PI / n;
         float ax = Mth.cos(a), az = Mth.sin(a), cx = Mth.cos(c), cz = Mth.sin(c), slope = (r0 - r1) / (y1 - y0);
         v(at, b, ax * r0, y0, az * r0, ax, slope, az, rgb, light);
         v(at, b, ax * r1, y1, az * r1, ax, slope, az, rgb, light);
         v(at, b, cx * r1, y1, cz * r1, cx, slope, cz, rgb, light);
         v(at, b, cx * r0, y0, cz * r0, cx, slope, cz, rgb, light);
      }
   }

   private static void fin(PoseStack pose, VertexConsumer b, float y0, float y1, float in, float out, int rgb, int light) {
      PoseStack.Pose at = pose.last();
      for (int s = -1; s <= 1; s += 2) {
         float z = s * 0.007F;
         float[][] q = {{in, y0}, {out, y0 - 0.03F}, {out, y0 + (y1 - y0) * 0.45F}, {in, y1}};
         for (int i = 0; i < 4; i++) {
            float[] c = q[s > 0 ? i : 3 - i];
            v(at, b, c[0], c[1], z, 0, 0, s, rgb, light);
         }
      }
   }

   private static void v(PoseStack.Pose at, VertexConsumer b, float x, float y, float z, float nx, float ny, float nz, int rgb, int light) {
      b.addVertex(at, x, y, z).setColor(0xFF000000 | rgb).setUv(0.5F, 0.5F).setOverlay(OverlayTexture.NO_OVERLAY).setLight(light).setNormal(at, nx, ny, nz);
   }

   @Override
   public ResourceLocation getTextureLocation(MissileEntity m) {
      return WHITE;
   }
}
