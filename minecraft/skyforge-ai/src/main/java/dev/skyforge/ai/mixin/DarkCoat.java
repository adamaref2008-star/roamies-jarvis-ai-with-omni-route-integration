package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Kit;
import dev.skyforge.client.SuitModel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/** Stealth: the gloss that is painted over the plates goes as dark as the plates under it. */
@Mixin(SuitModel.class)
public abstract class DarkCoat {
   @ModifyVariable(method = "renderToBuffer(Lcom/mojang/blaze3d/vertex/PoseStack;Lcom/mojang/blaze3d/vertex/VertexConsumer;III)V", at = @At("HEAD"), argsOnly = true, ordinal = 2)
   private int ai$coat(int argb) {
      return Kit.coat <= 0 ? argb : Kit.shade(argb, Kit.coat);
   }
}
