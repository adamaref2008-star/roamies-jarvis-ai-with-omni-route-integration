package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Jets;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** Draws jets that are worn in the Curios slots. */
@Mixin(targets = "dev.skyforge.client.SuitRender$SuitLayer")
public abstract class JetLook {
   @Redirect(method = "render(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/world/entity/LivingEntity;FFFFFF)V",
      at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/LivingEntity;getItemBySlot(Lnet/minecraft/world/entity/EquipmentSlot;)Lnet/minecraft/world/item/ItemStack;"))
   private ItemStack ai$jets(LivingEntity e, EquipmentSlot slot) {
      return Jets.piece(e, slot, e.getItemBySlot(slot));
   }
}
