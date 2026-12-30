package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import dev.skyforge.ai.forge.CoreSpec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.world.entity.LivingEntity;

@Mixin(value = SuitHelper.class, remap = false)
public abstract class CorePower {
   @Inject(method = "capacity", at = @At("RETURN"), cancellable = true)
   private static void ai$capacity(LivingEntity e, Suit s, CallbackInfoReturnable<Integer> cir) {
      CoreSpec c = Forge.coreIn(e);
      if (c != null) {
         cir.setReturnValue(Math.max(1, Math.round(cir.getReturnValue() * c.capacity)));
      }
   }
}
