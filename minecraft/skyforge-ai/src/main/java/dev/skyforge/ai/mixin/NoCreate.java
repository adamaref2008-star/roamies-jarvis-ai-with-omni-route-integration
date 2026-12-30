package dev.skyforge.ai.mixin;

import dev.skyforge.compat.Compat;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Overwrite;

/** Skyforge no longer hooks into the Create mod. The two still run side by side. */
@Mixin(value = Compat.class, remap = false)
public abstract class NoCreate {
   /** @author Skyforge @reason the connection to Create was taken out */
   @Overwrite
   public static boolean create() {
      return false;
   }
}
