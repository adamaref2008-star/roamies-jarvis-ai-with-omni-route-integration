package dev.skyforge.ai.mixin;

import dev.skyforge.client.Hud;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(value = Hud.class, remap = false)
public interface Scanning {
   @Accessor(value = "scanning", remap = false)
   static boolean ai$scanning() {
      throw new AssertionError();
   }
}
