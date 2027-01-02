package dev.skyforge.ai.heart;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.util.Mth;

/** The name on the front of a suit stand, and the ring of light under the suit in the suit's own colour. */
public final class StandLook implements BlockEntityRenderer<SuitStand.Plate> {
   @Override
   public void render(SuitStand.Plate b, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay) {
      long now = b.getLevel().getGameTime();
      if (now - b.looked > 8 || now < b.looked || b.seen != null && b.seen.isRemoved()) {
         b.looked = now;
         b.seen = SuitStand.on(b.getLevel(), b.getBlockPos());
      }
      Suit suit = b.seen == null ? null : b.seen.suit();
      Blueprint own = suit == null ? null : Forge.of(suit);
      int rgb = suit == null ? 0x3A5A70 : own == null ? 0x7FE8FF : own.glow;
      float time = now % 24000 + partial, beat = suit == null ? 0.35F : 0.8F + 0.12F * Mth.sin(time * 0.06F);
      pose.pushPose();
      pose.translate(0.5, 4 / 16F + 0.012F, 0.5);
      VertexConsumer vc = Gfx.energy(buffers);
      ring(vc, pose, 0.395F, 0.43F, 0.465F, rgb, beat, 0);
      if (suit != null) {                                      // a spark that runs round it
         ring(vc, pose, 0.40F, 0.43F, 0.46F, 0xFFFFFF, 0.9F, 1 + Mth.frac(time * 0.008F));
      }
      pose.popPose();
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      pose.mulPose(Axis.YP.rotationDegrees(-b.getBlockState().getValue(SuitStand.FACING).toYRot()));
      pose.translate(0, 1.75F / 16, 0.503F);
      Font font = Minecraft.getInstance().font;
      String name = suit == null ? "EMPTY" : suit.displayName.toUpperCase(java.util.Locale.ROOT);
      float size = Math.min(0.0115F, 0.78F / font.width(name));
      pose.scale(size, -size, size);
      font.drawInBatch(name, -font.width(name) / 2F, -4, suit == null ? 0xFF5A6C7A : 0xFFE8F4FF, false, pose.last().pose(), buffers, Font.DisplayMode.POLYGON_OFFSET, 0, 0xF000F0);
      pose.popPose();
   }

   /** Soft at both edges. {@code spark} from 1 to 2 lights only a short piece of it. */
   private static void ring(VertexConsumer vc, PoseStack pose, float in, float mid, float out, int rgb, float alpha, float spark) {
      var m = pose.last().pose();
      int n = 40;
      for (int i = 0; i < n; i++) {
         float a = i * Mth.TWO_PI / n, c = (i + 1) * Mth.TWO_PI / n, pa = alpha, pc = alpha;
         if (spark > 0) {
            pa *= Math.max(0, 1 - Mth.frac(spark - 1 - i / (float)n + 1) * 6);
            pc *= Math.max(0, 1 - Mth.frac(spark - 1 - (i + 1) / (float)n + 1) * 6);
            if (pa + pc <= 0) {
               continue;
            }
         }
         for (float edge : new float[]{in, out}) {
            at(vc, m, a, mid, rgb, pa);
            at(vc, m, a, edge, rgb, 0);
            at(vc, m, c, edge, rgb, 0);
            at(vc, m, c, mid, rgb, pc);
         }
      }
   }

   private static void at(VertexConsumer vc, org.joml.Matrix4f m, float a, float r, int rgb, float alpha) {
      vc.addVertex(m, Mth.cos(a) * r, 0, Mth.sin(a) * r).setColor(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, (int)(alpha * 255));
   }
}
