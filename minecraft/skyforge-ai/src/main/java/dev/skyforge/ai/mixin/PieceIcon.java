package dev.skyforge.ai.mixin;

import dev.skyforge.ai.view.Icons;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = GuiGraphics.class, remap = false)
public abstract class PieceIcon {
   @Inject(method = "renderItem(Lnet/minecraft/world/entity/LivingEntity;Lnet/minecraft/world/level/Level;Lnet/minecraft/world/item/ItemStack;IIII)V", at = @At("HEAD"), cancellable = true)
   private void ai$picture(LivingEntity who, Level level, ItemStack stack, int x, int y, int seed, int deep, CallbackInfo ci) {
      if (Icons.draw((GuiGraphics)(Object)this, stack, x, y)) {
         ci.cancel();
      }
   }
}
