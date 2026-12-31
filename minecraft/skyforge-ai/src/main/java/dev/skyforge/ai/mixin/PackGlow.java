package dev.skyforge.ai.mixin;

import dev.skyforge.client.gfx.Gfx;
import net.minecraft.client.renderer.RenderType;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.gen.Accessor;

/** What the suits' lights are drawn with while a shader pack is on. */
@Mixin(value = Gfx.class, remap = false)
public interface PackGlow {
   @Mutable
   @Accessor(value = "PACK_ENERGY", remap = false)
   static void ai$energy(RenderType t) {
      throw new AssertionError();
   }

   @Mutable
   @Accessor(value = "PACK_FIRE", remap = false)
   static void ai$fire(RenderType t) {
      throw new AssertionError();
   }
}
