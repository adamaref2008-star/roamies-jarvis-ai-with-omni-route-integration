package dev.skyforge.ai.forge;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.motion.Plates;
import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.client.Draw;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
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
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * A round machine with three ribs that curve up to a crown. The suit is first a turning hologram, then bare plates fly
 * in and are welded from the boots up, then a ring of light passes over it and leaves the paint behind.
 */
public class PrinterRenderer implements BlockEntityRenderer<PrinterBlock.Machine> {
   private static final float FLOOR = 0.19F, SUIT = 2.1F, SCAN = 0.13F, BUILT = 0.8F;
   private static final int STEPS = 9;
   private final ModelPart rib = part(CubeListBuilder.create().texOffs(0, 32).addBox(-1.4F, 0, -1.2F, 2.8F, 6, 2.4F).texOffs(96, 32).addBox(-0.8F, 0.4F, -1.8F, 1.6F, 5, 0.7F));
   private final ModelPart foot = part(CubeListBuilder.create().texOffs(96, 32).addBox(-3, 0, -3, 6, 3.4F, 6).texOffs(64, 32).addBox(-2, 3.2F, -2, 4, 1.4F, 4));
   private final ModelPart crown = part(CubeListBuilder.create().texOffs(32, 32).addBox(-2.1F, -0.9F, -0.9F, 4.2F, 1.8F, 1.8F));
   private final ModelPart head = part(CubeListBuilder.create().texOffs(0, 32).addBox(-1.9F, -1.4F, -1.6F, 3.8F, 2.8F, 3).texOffs(64, 32).addBox(-0.9F, -0.8F, 1.2F, 1.8F, 1.6F, 2.2F));

   private static ModelPart part(CubeListBuilder cubes) {
      MeshDefinition mesh = new MeshDefinition();
      mesh.getRoot().addOrReplaceChild("p", cubes, PartPose.ZERO);
      ModelPart p = LayerDefinition.create(mesh, 128, 128).bakeRoot().getChild("p");
      HardSurface.apply(p, null);
      return p;
   }

   /** How far out a rib is at a height from 0 to 1, and how high that is. */
   private static float out(float t) {
      return 0.98F + 0.16F * Mth.sin(t * 2.4F) - 0.68F * t * t * t;
   }

   private static float high(float t) {
      return 0.08F + 2.6F * t;
   }

   @Override
   public AABB getRenderBoundingBox(PrinterBlock.Machine m) {
      return new AABB(m.getBlockPos()).inflate(1.6, 3, 1.6);
   }

   @Override
   public void render(PrinterBlock.Machine m, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay) {
      Suit suit = m.suit();
      Blueprint b = suit == null ? null : Forge.of(suit);
      int colour = b == null ? 0x4FE8FF : b.glow;
      boolean busy = suit != null && m.age < PrinterBlock.TIME;
      float time = m.getLevel().getGameTime() % 100000 + partial;
      float done = suit == null ? 0 : Math.min(1, (m.age + (busy ? partial : 0)) / PrinterBlock.TIME);
      Player inside = suit != null ? null : SuitUp.inside(m.getBlockPos(), m.getLevel());
      RenderType metal = Gfx.clearCoat() ? SuitTypes.coat(SuitArmorItem.file("cradle")) : RenderType.armorCutoutNoCull(SuitArmorItem.file("cradle"));
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      pose.mulPose(Axis.YP.rotationDegrees(suit != null ? -m.yaw : 0));
      for (int i = 0; i < 3; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 120 + 180));       // one behind, two at the sides, so the front is open
         pose.pushPose();
         pose.translate(0, 0, out(0));
         foot.render(pose, buffers.getBuffer(metal), light, overlay);
         pose.popPose();
         for (int k = 0; k < STEPS; k++) {
            float t = k / (float)STEPS, n = (k + 1) / (float)STEPS, dy = high(n) - high(t), dz = out(n) - out(t);
            pose.pushPose();
            pose.translate(0, high(t), out(t));
            pose.mulPose(Axis.XP.rotation((float)Math.atan2(dz, dy)));
            pose.scale(1 - t * 0.35F, (float)Math.hypot(dy, dz) * 16 / 5.7F, 1 - t * 0.35F);
            rib.render(pose, buffers.getBuffer(metal), light, overlay);
            pose.popPose();
         }
         pose.popPose();
      }
      for (int i = 0; i < 12; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 30));
         pose.translate(0, high(1), out(1));
         crown.render(pose, buffers.getBuffer(metal), light, overlay);
         pose.popPose();
      }
      // where the work is happening, for the heads that ride on the ribs
      float at = suit == null ? inside != null ? 0.5F + 0.42F * Mth.sin(time * 0.07F) : 0.94F : !busy ? 0.94F
         : done < SCAN ? 0.05F + 0.85F * done / SCAN : done < BUILT ? 0.06F + 0.74F * (done - SCAN) / (BUILT - SCAN) : 0.88F - 0.8F * (done - BUILT) / (1 - BUILT);
      for (int i = 0; i < 3; i++) {
         float ride = Mth.clamp(at + (busy && done >= SCAN && done < BUILT ? 0.05F * Mth.sin(time * 0.31F + i * 2.1F) : 0), 0.03F, 0.95F);
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 120 + 180));
         pose.translate(0, high(ride), out(ride) - 0.12F);
         pose.mulPose(Axis.YP.rotationDegrees(180));
         head.render(pose, buffers.getBuffer(metal), light, overlay);
         pose.popPose();
      }
      if (suit != null) {
         suit(m, suit, done, colour, pose, buffers, light);
      }
      VertexConsumer vc = Gfx.energy(buffers);
      lights(pose, vc, colour, time, busy || inside != null);
      if (busy || inside != null) {
         for (int i = 0; i < 3; i++) {
            float a = (i * 120 + 180) * Mth.DEG_TO_RAD, r = out(at) - 0.3F, x = Mth.sin(a) * r, z = Mth.cos(a) * r;
            float reach = 0.2F + 0.12F * Mth.sin(time * (0.4F + i * 0.05F) + i);
            Vec3 from = new Vec3(x, high(at), z), to = new Vec3(Mth.sin(a + reach) * 0.24, high(at) + 0.1 * Mth.sin(time * 0.37F + i), Mth.cos(a + reach) * 0.24);
            boolean weld = inside != null || done >= SCAN && done < BUILT;
            Draw.beam(vc, pose, from, to, weld ? 0.022F : 0.012F, weld ? 0xFFD9A8 : colour, 0.95F);
            Draw.beam(vc, pose, from, to, 0.07F, weld ? 0xFF8A3A : colour, 0.24F);
            if (weld) {
               pose.pushPose();
               pose.translate(to.x, to.y, to.z);
               Draw.orb(vc, pose, 0.05F + 0.03F * Mth.sin(time * 2.3F + i), 0xFFB066, 0.8F);
               pose.popPose();
               if (!Gfx.mirroring && m.getLevel().random.nextInt(9) == 0 && !Minecraft.getInstance().isPaused()) {
                  Vector3f w = pose.last().pose().transformPosition(new Vector3f((float)to.x, (float)to.y, (float)to.z));
                  Vec3 cam = Minecraft.getInstance().gameRenderer.getMainCamera().getPosition();
                  if (Gfx.inLevel()) {
                     m.getLevel().addParticle(ParticleTypes.ELECTRIC_SPARK, w.x + cam.x, w.y + cam.y, w.z + cam.z, Mth.sin(a) * 0.5, 0.25, Mth.cos(a) * 0.5);
                  }
               }
            }
         }
      }
      if (busy && (done < SCAN || done >= BUILT)) {
         // the ring that scans on the way up and paints on the way down
         float y = FLOOR + SUIT * (done < SCAN ? done / SCAN : 1 - (done - BUILT) / (1 - BUILT));
         for (int i = 0; i < 3; i++) {
            pose.pushPose();
            pose.translate(0, y + i * 0.035F, 0);
            pose.mulPose(Axis.XP.rotationDegrees(90));
            Draw.ring(vc, pose, 0.62F - i * 0.03F, 0.67F - i * 0.03F, 40, 0, 1, i == 0 ? 0xFFFFFF : colour, 0.9F - i * 0.28F);
            pose.popPose();
         }
      }
      pose.popPose();
   }

   private static void lights(PoseStack pose, VertexConsumer vc, int colour, float time, boolean busy) {
      for (int i = 0; i < 3; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 120 + 180));
         Vec3 was = null;
         for (int k = 0; k <= STEPS; k++) {
            float t = k / (float)STEPS, pulse = 0.45F + 0.55F * Math.max(0, Mth.sin(time * (busy ? 0.35F : 0.08F) - k * 0.8F));
            Vec3 now = new Vec3(0, high(t) + 0.02, out(t) - 0.125);
            if (was != null) {
               Draw.beam(vc, pose, was, now, 0.028F, colour, pulse);
            }
            was = now;
         }
         pose.popPose();
      }
      float[][] rings = {{0.7F, 0.73F, 1, 0, 0.9F}, {0.56F, 0.58F, 0.72F, 0.03F, 0.7F}, {0.43F, 0.45F, 0.4F, -0.045F, 0.8F}};
      for (float[] r : rings) {
         pose.pushPose();
         pose.translate(0, FLOOR + 0.012F, 0);
         pose.mulPose(Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, r[0], r[1], 40, time * r[3], r[2], colour, r[4] * (busy ? 1 : 0.65F));
         pose.popPose();
      }
      // the halo under the crown
      pose.pushPose();
      pose.translate(0, high(1) - 0.16F + 0.02F * Mth.sin(time * 0.06F), 0);
      pose.mulPose(Axis.XP.rotationDegrees(90));
      pose.mulPose(Axis.ZP.rotation(time * (busy ? 0.09F : 0.02F)));
      for (int i = 0; i < 4; i++) {
         Draw.ring(vc, pose, 0.27F, 0.32F, 24, i * Mth.HALF_PI, 0.17F, colour, 0.95F);
      }
      Draw.ring(vc, pose, 0.2F, 0.22F, 24, 0, 1, 0xFFFFFF, 0.5F);
      pose.popPose();
   }

   private static void suit(PrinterBlock.Machine m, Suit suit, float done, int colour, PoseStack pose, MultiBufferSource buffers, int light) {
      var player = Minecraft.getInstance().player;
      if (player == null) {
         return;
      }
      float time = m.getLevel().getGameTime() % 100000;
      pose.pushPose();
      pose.translate(0, FLOOR, 0);
      Matrix4f at = pose.last().pose();
      Vector3f floor = at.transformPosition(new Vector3f()), up = at.transformPosition(new Vector3f(0, 1, 0)).sub(floor);
      boolean scan = done < SCAN;
      float spin = scan ? 1 - done / SCAN : 0;
      pose.mulPose(Axis.YP.rotationDegrees(180 + 360 * spin * spin));
      pose.scale(-1, -1, 1);
      pose.translate(0, -1.58, 0);
      float paintLine = done >= 1 ? -1 : done < BUILT ? 100 : SUIT * (1 - (done - BUILT) / (1 - BUILT));
      int n = 0;
      for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.FEET, EquipmentSlot.LEGS, EquipmentSlot.CHEST, EquipmentSlot.HEAD}) {
         SuitModel body = SuitRender.model(suit, slot, player);
         Dress.stand(body, slot);
         ResourceLocation paint = SuitArmorItem.texture(suit, 0, false);
         RenderType solid = Gfx.clearCoat() ? SuitTypes.coat(paint) : RenderType.armorCutoutNoCull(paint), glow = SuitTypes.glow(SuitArmorItem.texture(suit, 0, true));
         float part = ((done - SCAN) / (BUILT - SCAN)) * 4 - n++;     // this piece's share of the building
         if (part < 1) {
            float k = scan ? 0.3F + 0.06F * Mth.sin(time * 0.9F) : 0.13F;
            float edge = scan ? SUIT * done / SCAN : 100;
            body.renderToBuffer(pose, new Cut(buffers.getBuffer(SuitTypes.glow(paint)), floor, up, edge, true), 15728640, OverlayTexture.NO_OVERLAY, 0xFF000000 | Skins.mix(0, colour, k));
         }
         if (part <= 0) {
            continue;
         }
         if (done < BUILT) {
            RenderType steel = Gfx.clearCoat() ? SuitTypes.coat(Dress.bare()) : RenderType.armorCutoutNoCull(Dress.bare());
            Plates.draw(body, pose, buffers.getBuffer(steel), light, -1, 1.1F, order -> (part * 1.7F - order * 0.7F) / 0.98F, null);
            continue;
         }
         if (done < 1) {
            RenderType steel = Gfx.clearCoat() ? SuitTypes.coat(Dress.bare()) : RenderType.armorCutoutNoCull(Dress.bare());
            body.renderToBuffer(pose, new Cut(buffers.getBuffer(steel), floor, up, paintLine, true), light, OverlayTexture.NO_OVERLAY);
         }
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(solid), floor, up, paintLine, false), light, OverlayTexture.NO_OVERLAY);
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(glow), floor, up, paintLine, false), 15728640, OverlayTexture.NO_OVERLAY);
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
