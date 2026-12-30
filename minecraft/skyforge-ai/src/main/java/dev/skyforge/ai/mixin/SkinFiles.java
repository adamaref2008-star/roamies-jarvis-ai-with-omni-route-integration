package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import dev.skyforge.ai.forge.Skins;
import dev.skyforge.suit.SuitArmorItem;
import net.minecraft.resources.ResourceLocation;

@Mixin(value = SuitArmorItem.class, remap = false)
public abstract class SkinFiles {
   @Inject(method = "file", at = @At("HEAD"), cancellable = true)
   private static void ai$file(String name, CallbackInfoReturnable<ResourceLocation> cir) {
      ResourceLocation at = name.startsWith("forge") ? Skins.file(name) : null;
      if (at != null) {
         cir.setReturnValue(at);
      }
   }
}
