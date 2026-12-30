package dev.skyforge.ai.forge;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/** Four posts, a frame that climbs them, and the suit appearing under its beams. */
public class PrinterRenderer implements BlockEntityRenderer<PrinterBlock.Machine> {
   private static final float WIDE = 0.86F, TALL = 2.55F, FLOOR = 0.19F, SUIT = 2.1F;
   private final ModelPart post = part(CubeListBuilder.create().texOffs(96, 32).addBox(-2, 0, -2, 4, 3, 4).texOffs(0, 32).addBox(-1.1F, 3, -1.1F, 2.2F, 13, 2.2F)
      .texOffs(32, 32).addBox(-1.1F, 16, -1.1F, 2.2F, 13, 2.2F).texOffs(0, 32).addBox(-1.1F, 29, -1.1F, 2.2F, 11, 2.2F).texOffs(64, 32).addBox(-1.8F, 39, -1.8F, 3.6F, 2, 3.6F));
   private final ModelPart rail = part(CubeListBuilder.create().texOffs(32, 32).addBox(-13.7F, -0.8F, -0.8F, 13.7F, 1.6F, 1.6F).texOffs(32, 32).addBox(0, -0.8F, -0.8F, 13.7F, 1.6F, 1.6F));
   private final ModelPart head = part(CubeListBuilder.create().texOffs(0, 32).addBox(-1.7F, -1.5F, -1.5F, 3.4F, 3, 3).texOffs(64, 32).addBox(-0.8F, -0.7F, 1.2F, 1.6F, 1.4F, 1.8F));

   private static ModelPart part(CubeListBuilder cubes) {
      MeshDefinition mesh = new MeshDefinition();
      mesh.getRoot().addOrReplaceChild("p", cubes, PartPose.ZERO);
      ModelPart p = LayerDefinition.create(mesh, 128, 128).bakeRoot().getChild("p");
      HardSurface.apply(p, null);
      return p;
   }

   @Override
   public AABB getRenderBoundingBox(PrinterBlock.Machine m) {
      return new AABB(m.getBlockPos()).inflate(1.5, 3, 1.5);
   }

   @Override
   public void render(PrinterBlock.Machine m, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay) {
      Suit suit = m.suit();
      Blueprint b = suit == null ? null : Forge.of(suit);
      int colour = b == null ? 0x4FE8FF : b.glow;
      boolean busy = suit != null && m.age < PrinterBlock.TIME;
      float time = m.getLevel().getGameTime() % 100000 + partial;
      float done = suit == null ? 0 : Math.min(1, (m.age + (busy ? partial : 0)) / PrinterBlock.TIME);
      float cut = FLOOR + done * SUIT, frame = busy ? cut + 0.06F : TALL - 0.2F;
      RenderType metal = Gfx.clearCoat() ? SuitTypes.coat(SuitArmorItem.file("cradle")) : RenderType.armorCutoutNoCull(SuitArmorItem.file("cradle"));
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 90));
         pose.pushPose();
         pose.translate(WIDE, 0, WIDE);
         post.render(pose, buffers.getBuffer(metal), light, overlay);
         pose.popPose();
         for (float y : new float[]{TALL, frame}) {
            pose.pushPose();
            pose.translate(0, y, WIDE);
            rail.render(pose, buffers.getBuffer(metal), light, overlay);
            pose.popPose();
         }
         pose.popPose();
      }
      if (suit != null) {
         suit(m, suit, done, colour, pose, buffers, light);
      }
      for (int i = 0; i < 4; i++) {
         float slide = busy ? Mth.sin(time * (0.22F + i * 0.03F) + i * 1.7F) * 0.55F : 0;
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 90 + 180));
         pose.translate(slide, frame, -WIDE);
         head.render(pose, buffers.getBuffer(metal), light, overlay);
         if (busy) {
            VertexConsumer vc = Gfx.energy(buffers);
            Vec3 to = new Vec3(-slide * 0.55, -0.05, WIDE - 0.1);
            Draw.beam(vc, pose, new Vec3(0, 0, 0.18), to, 0.025F, colour, 0.95F);
            Draw.beam(vc, pose, new Vec3(0, 0, 0.18), to, 0.07F, colour, 0.25F);
         }
         pose.popPose();
      }
      VertexConsumer vc = Gfx.energy(buffers);
      pose.pushPose();
      pose.translate(0, FLOOR + 0.01, 0);
      pose.mulPose(Axis.XP.rotationDegrees(90));
      Draw.ring(vc, pose, 0.42F, 0.45F, 32, 0, 1, colour, busy ? 1 : 0.6F);
      Draw.ring(vc, pose, 0.3F, 0.32F, 24, time * 0.04F, 0.7F, colour, 0.7F);
      pose.popPose();
      if (busy) {
         pose.pushPose();
         pose.translate(0, cut, 0);
         pose.mulPose(Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, 0.5F, 0.53F, 4, Mth.PI / 4, 1, colour, 0.8F);
         pose.popPose();
         if (!Gfx.mirroring && m.getLevel().random.nextInt(5) == 0 && !Minecraft.getInstance().isPaused()) {
            double a = m.getLevel().random.nextDouble() * Math.PI * 2;
            Vec3 at = Vec3.atBottomCenterOf(m.getBlockPos()).add(Math.cos(a) * 0.3, cut, Math.sin(a) * 0.2);
            m.getLevel().addParticle(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, Math.cos(a) * 0.5, 0.2, Math.sin(a) * 0.5);
         }
      }
      pose.popPose();
   }

   private static void suit(PrinterBlock.Machine m, Suit suit, float done, int colour, PoseStack pose, MultiBufferSource buffers, int light) {
      var player = Minecraft.getInstance().player;
      if (player == null) {
         return;
      }
      pose.pushPose();
      pose.translate(0, FLOOR, 0);
      Matrix4f at = pose.last().pose();
      Vector3f floor = at.transformPosition(new Vector3f()), up = at.transformPosition(new Vector3f(0, 1, 0)).sub(floor);
      float edge = done >= 1 ? 100 : done * SUIT;
      pose.mulPose(Axis.YP.rotationDegrees(180 - m.yaw));
      pose.scale(-1, -1, 1);
      pose.translate(0, -1.58, 0);
      ResourceLocation paint = SuitArmorItem.texture(suit, 0, false);
      RenderType solid = Gfx.clearCoat() ? SuitTypes.coat(paint) : RenderType.armorCutoutNoCull(paint), glow = SuitTypes.glow(SuitArmorItem.texture(suit, 0, true));
      int ghost = 0xFF000000 | Skins.mix(0, colour, 0.16F);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         SuitModel body = SuitRender.model(suit, slot, player);
         for (ModelPart part : new ModelPart[]{body.head, body.body, body.rightArm, body.leftArm, body.rightLeg, body.leftLeg}) {
            part.resetPose();
         }
         body.head.setPos(0, 0, 0);
         body.body.setPos(0, 0, 0);
         body.rightArm.setPos(-5, 2, 0);
         body.leftArm.setPos(5, 2, 0);
         body.rightLeg.setPos(-1.9F, 12, 0);
         body.leftLeg.setPos(1.9F, 12, 0);
         body.rightArm.zRot = 0.08F;
         body.leftArm.zRot = -0.08F;
         body.showOnly(slot);
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(solid), floor, up, edge, true), light, OverlayTexture.NO_OVERLAY);
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(glow), floor, up, edge, true), 15728640, OverlayTexture.NO_OVERLAY);
         if (done < 1) {
            body.renderToBuffer(pose, new Cut(buffers.getBuffer(SuitTypes.glow(paint)), floor, up, edge, false), 15728640, OverlayTexture.NO_OVERLAY, ghost);
         }
      }
      pose.popPose();
   }

   /** Lets through only what is below the print line (or only what is above it), squaring off what crosses it. */
   private static final class Cut implements VertexConsumer {
      private final VertexConsumer out;
      private final Vector3f floor, up;
      private final float edge;
      private final boolean below;
      private final float[][] v = new float[4][9];
      private final int[][] w = new int[4][3];
      private int n;

      Cut(VertexConsumer out, Vector3f floor, Vector3f up, float edge, boolean below) {
         this.out = out;
         this.floor = floor;
         this.up = up;
         this.edge = edge;
         this.below = below;
      }

      @Override
      public void addVertex(float x, float y, float z, int color, float u, float t, int overlay, int light, float nx, float ny, float nz) {
         float h = (x - floor.x) * up.x + (y - floor.y) * up.y + (z - floor.z) * up.z;
         v[n] = new float[]{x, y, z, u, t, nx, ny, nz, h};
         w[n] = new int[]{color, overlay, light};
         if (++n < 4) {
            return;
         }
         n = 0;
         boolean any = false;
         for (float[] k : v) {
            any |= below ? k[8] <= edge : k[8] >= edge;
         }
         if (!any) {
            return;
         }
         for (int i = 0; i < 4; i++) {
            float[] k = v[i];
            float over = below ? Math.max(0, k[8] - edge) : Math.min(0, k[8] - edge);
            out.addVertex(k[0] - up.x * over, k[1] - up.y * over, k[2] - up.z * over, w[i][0], k[3], k[4], w[i][1], w[i][2], k[5], k[6], k[7]);
         }
      }

      @Override
      public VertexConsumer addVertex(float x, float y, float z) {
         return this;
      }

      @Override
      public VertexConsumer setColor(int r, int g, int b, int a) {
         return this;
      }

      @Override
      public VertexConsumer setUv(float u, float t) {
         return this;
      }

      @Override
      public VertexConsumer setUv1(int u, int t) {
         return this;
      }

      @Override
      public VertexConsumer setUv2(int u, int t) {
         return this;
      }

      @Override
      public VertexConsumer setNormal(float x, float y, float z) {
         return this;
      }
   }
}
