package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.motion.Jets;
import dev.skyforge.client.Draw;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Every other flame in the mod (the flame jet, missiles, explosions) gets the painted fire too. */
@Mixin(value = Draw.class, remap = false)
public abstract class FireLook {
   @Inject(method = "fire", at = @At("HEAD"), cancellable = true)
   private static void ai$painted(VertexConsumer vc, PoseStack pose, float radius, float length, int[] ramp, float alpha, float time, float seed, float wild, CallbackInfo ci) {
      if (Jets.other(pose, radius, length, ramp, alpha, time, seed, wild)) {
         ci.cancel();
      }
   }
}
