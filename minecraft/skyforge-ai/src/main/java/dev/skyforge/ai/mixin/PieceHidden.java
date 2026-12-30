package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.client.PieceRenderer;
import dev.skyforge.deploy.PieceEntity;
import net.minecraft.client.renderer.MultiBufferSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = PieceRenderer.class, remap = false)
public abstract class PieceHidden {
   @Inject(method = "render(Ldev/skyforge/deploy/PieceEntity;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At("HEAD"), cancellable = true)
   private void ai$plates(PieceEntity e, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light, CallbackInfo ci) {
      if (SuitUp.takes(e)) {
         ci.cancel();
      }
   }
}
