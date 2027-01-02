package dev.skyforge.ai.forge;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.Vec3;

/** The Nano Core: the nano suits' spiral of light, held in a six-sided frame that nanites keep building and taking apart. */
public final class Heart {
   private Heart() {
   }

   public static boolean nano(CoreSpec c) {
      return c != null && c == Forge.cores().get(Forge.NANO);
   }

   /** On the chest of whoever has one fitted. */
   public static void worn(PoseStack pose, MultiBufferSource buffers, int light, ModelPart body, LivingEntity e, float time) {
      Suit suit = SuitHelper.worn(e, EquipmentSlot.CHEST);
      CoreSpec own = Forge.coreSeen(e);
      if (suit == null || suit == Suit.RIG || !SuitHelper.powered(e) || !nano(own) && (own == null || !own.shaped())) {
         return;
      }
      float depth = (suit == Suit.COLOSSUS ? -4.3F : suit.nano() ? -3.25F : -3.8F) * HardSurface.TORSO.blend(SuitModel.shape(suit)).z(3.5F) - 0.35F;
      Blueprint b = Forge.of(suit);
      if (b != null && b.shape != null && b.shape.lean) {
         depth = -2.35F;
      } else if (b != null && b.art.equals("aurelian")) {
         depth = -2.6F;                                       // sunk between the breastplates
      }
      pose.pushPose();
      body.translateAndRotate(pose);
      pose.translate(0, 3.5F / 16, depth / 16 - 0.05F);
      if (own.shaped()) {
         var state = dev.skyforge.client.ClientState.POSES.get(e.getId());
         float live = dev.skyforge.client.Fx.awake(e, time) * (state != null && (state.firing() || state.boosting()) ? 1.2F : 0.95F);
         pose.mulPose(Axis.XP.rotationDegrees(180));             // a body hangs upside down from its neck
         pose.translate(0, 0, 0.02F);
         dev.skyforge.ai.motion.CoreLook.frame(pose, buffers, light, own, 0.125F, 0xFFD2DAE4);
         pose.translate(0, 0, 0.012F);
         dev.skyforge.ai.motion.CoreLook.light(pose, Gfx.energy(buffers), own, 0.125F, time, live);
         pose.popPose();
         return;
      }
      cage(pose, Gfx.energy(buffers), 0.155F, time, 0x4C9BFF, 0.85F);
      pose.popPose();
   }

   /** A core of any design by itself, for showing: {@code size} is its radius. */
   public static void show(PoseStack pose, VertexConsumer vc, CoreSpec c, float size, float time) {
      int rgb = c.colour;
      if (nano(c)) {
         Draw.galaxy(vc, pose, size * 0.62F, time * 0.05F, 1, 0xA8D0FF, rgb, 1);
         cage(pose, vc, size, time, 0x1E5FE0, 0.6F);
         return;
      }
      if (c.shaped()) {
         pose.pushPose();
         pose.mulPose(Axis.XP.rotationDegrees(180));           // a screen counts downwards
         dev.skyforge.ai.motion.CoreLook.light(pose, vc, c, size * 0.95F, time, 1);
         pose.popPose();
         return;
      }
      pose.pushPose();
      pose.mulPose(Axis.ZP.rotation(time * 0.01F));
      Draw.ring(vc, pose, size * 0.92F, size, 40, 0, 1, rgb, 0.9F);
      for (int i = 0; i < c.tier + 2; i++) {
         Draw.ring(vc, pose, size * 0.7F, size * 0.84F, 24, i * Mth.TWO_PI / (c.tier + 2), 0.55F / (c.tier + 2), rgb, 0.7F);
      }
      pose.mulPose(Axis.ZP.rotation(-time * 0.035F));
      for (int i = 0; i < c.tier; i++) {
         pose.pushPose();
         pose.mulPose(Axis.ZP.rotation(i * Mth.TWO_PI / c.tier));
         pose.translate(0, c.tier == 1 ? 0 : -size * 0.26F, 0);
         Draw.crystal(vc, pose, size * 0.15F, size * 0.34F, time * 0.04F + i, rgb, 1);
         pose.popPose();
      }
      Draw.orb(vc, pose, size * (0.22F + 0.03F * Mth.sin(time * 0.15F)), 0xFFFFFF, 0.5F);
      pose.popPose();
   }

   private static void cage(PoseStack pose, VertexConsumer vc, float size, float time, int rgb, float alpha) {
      for (int layer = 0; layer < 2; layer++) {
         float r = size * (layer == 0 ? 1 : 0.8F), turn = (layer == 0 ? 1 : -1) * time * 0.012F;
         for (int i = 0; i < 6; i++) {
            float a = turn + i * Mth.TWO_PI / 6, b = turn + (i + 1) * Mth.TWO_PI / 6;
            // each side grows from one corner to the next and thins out again behind
            float grow = Mth.clamp(0.72F + 0.5F * Mth.sin(time * 0.07F + i * 1.9F + layer), 0.25F, 1);
            Vec3 from = new Vec3(Mth.cos(a) * r, Mth.sin(a) * r, 0), to = new Vec3(Mth.cos(b) * r, Mth.sin(b) * r, 0);
            Draw.beam(vc, pose, from, from.lerp(to, grow), size * (layer == 0 ? 0.07F : 0.035F), layer == 0 ? rgb : 0xBFE0FF, alpha * (layer == 0 ? 0.95F : 0.6F));
            pose.pushPose();
            pose.translate(from.x, from.y, 0);
            Draw.orb(vc, pose, size * 0.09F, 0xE6F4FF, alpha * 0.8F);
            pose.popPose();
         }
      }
      for (int i = 0; i < 7; i++) {
         float t = (time * 0.011F + i / 7F) % 1, a = i * 2.4F + t * 5, r = size * (1.28F - 0.72F * t);
         pose.pushPose();
         pose.translate(Mth.cos(a) * r, Mth.sin(a) * r, -size * 0.12F * Mth.sin(t * Mth.PI));
         Draw.orb(vc, pose, size * 0.05F, rgb, alpha * Mth.sin(t * Mth.PI));
         pose.popPose();
      }
   }
}
