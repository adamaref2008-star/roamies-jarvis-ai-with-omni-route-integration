package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Kit;
import dev.skyforge.client.Fx;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** A suit in its stealth shape shows no lights. */
@Mixin(value = Fx.class, remap = false)
public abstract class LightsOut {
   @Inject(method = "awake", at = @At("RETURN"), cancellable = true)
   private static void ai$out(LivingEntity e, float time, CallbackInfoReturnable<Float> ci) {
      float dark = Kit.dark(e);
      if (dark > 0) {
         ci.setReturnValue(ci.getReturnValue() * (1 - dark));
      }
   }
}
