package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.motion.Fade;
import dev.skyforge.client.gfx.Gfx;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The suits' lights fade to clear, not to grey, while a shader pack is on. */
@Mixin(value = Gfx.class, remap = false)
public abstract class PackFade {
   @Inject(method = "energy", at = @At("RETURN"), cancellable = true)
   private static void ai$clear(CallbackInfoReturnable<VertexConsumer> cir) {
      if (Gfx.shaderPack()) {
         cir.setReturnValue(new Fade(cir.getReturnValue()));
      }
   }
}
