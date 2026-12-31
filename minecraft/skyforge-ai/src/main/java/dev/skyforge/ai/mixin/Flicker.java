package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Hurt;
import dev.skyforge.client.Fx;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Eyes, core and light lines stutter when the core is nearly empty or the chest plate is broken. */
@Mixin(value = Fx.class, remap = false)
public abstract class Flicker {
   @Inject(method = "awake", at = @At("RETURN"), cancellable = true)
   private static void ai$stutter(LivingEntity e, float time, CallbackInfoReturnable<Float> cir) {
      if (e instanceof Player p && cir.getReturnValue() > 0.35F) {
         cir.setReturnValue(cir.getReturnValue() * Hurt.lights(p, time));
      }
   }
}
