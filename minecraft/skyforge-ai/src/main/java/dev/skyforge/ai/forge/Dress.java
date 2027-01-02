package dev.skyforge.ai.forge;

import com.mojang.blaze3d.platform.NativeImage;
import dev.skyforge.client.SuitModel;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlot;

/** Suits standing by themselves, for the machine and the design bench. */
final class Dress {
   private static ResourceLocation bare;

   private Dress() {
   }

   static void stand(SuitModel body, EquipmentSlot slot) {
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
      body.young = false;                                   // until something wears it, a model thinks it is a child
      body.showOnly(slot);
   }

   /** Brushed steel, for plates that haven't been painted yet. */
   static ResourceLocation bare() {
      if (bare == null) {
         NativeImage img = new NativeImage(128, 128, false);
         java.util.Random r = new java.util.Random(4);
         for (int y = 0; y < 128; y++) {
            int streak = r.nextInt(22);
            for (int x = 0; x < 128; x++) {
               int k = 128 + streak + r.nextInt(12) - (y % 16 == 0 || x % 32 == 0 ? 46 : 0);
               img.setPixelRGBA(x, y, 0xFF000000 | Math.min(255, k + 12) << 16 | k + 4 << 8 | k);
            }
         }
         bare = ResourceLocation.fromNamespaceAndPath("skyforge", "forged/bare");
         Minecraft.getInstance().getTextureManager().register(bare, new DynamicTexture(img));
      }
      return bare;
   }
}
