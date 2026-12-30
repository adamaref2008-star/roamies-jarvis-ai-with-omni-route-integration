package dev.skyforge.ai.mixin;

import dev.skyforge.ai.gear.Running;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Any wall is a ladder to a suit that can climb: push into it to go up, sneak to hang on. */
@Mixin(LivingEntity.class)
public abstract class Climber {
   @Inject(method = "onClimbable", at = @At("RETURN"), cancellable = true)
   private void ai$climb(CallbackInfoReturnable<Boolean> ci) {
      if (!ci.getReturnValueZ() && (Object)this instanceof Player p && Running.grips(p)) {
         ci.setReturnValue(true);
      }
   }
}
