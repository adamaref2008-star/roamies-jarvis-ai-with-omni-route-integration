package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Glow;
import dev.skyforge.client.SuitRender;
import dev.skyforge.suit.Suit;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import com.llamalad7.mixinextras.sugar.Local;

/** While a shot charges, the palm glows in the colour of that fire. */
@Mixin(value = SuitRender.SuitLayer.class, remap = false)
public abstract class PalmTint {
   @Redirect(method = "energy", at = @At(value = "INVOKE", target = "Ldev/skyforge/client/SuitRender;glowColor(Ldev/skyforge/suit/Suit;)I"))
   private int ai$palm(Suit suit, @Local(argsOnly = true) LivingEntity e) {
      return Glow.palm(e);
   }
}
