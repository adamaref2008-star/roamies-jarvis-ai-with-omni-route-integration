package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.SuitModel;
import dev.skyforge.suit.Suit;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(value = SuitModel.class, remap = false)
public abstract class SuitShape {
   @ModifyVariable(method = {"create", "engineDepth", "shape"}, at = @At("HEAD"), argsOnly = true)
   private static Suit ai$base(Suit suit) {
      return Forge.base(suit);
   }
}
