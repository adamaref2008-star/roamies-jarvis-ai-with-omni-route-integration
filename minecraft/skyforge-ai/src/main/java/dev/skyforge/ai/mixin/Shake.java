package dev.skyforge.ai.mixin;

import dev.skyforge.client.Fx;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(value = Fx.class, remap = false)
public interface Shake {
   @Accessor(value = "shake", remap = false)
   static void ai$shake(float amount) {
      throw new AssertionError();
   }
}
