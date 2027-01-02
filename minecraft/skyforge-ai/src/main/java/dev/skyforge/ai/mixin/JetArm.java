package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Jets;
import dev.skyforge.client.ClientSetup;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** The same, on your own arm. */
@Mixin(value = ClientSetup.class, remap = false)
public abstract class JetArm {
   @Redirect(method = "renderArm", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/player/AbstractClientPlayer;getItemBySlot(Lnet/minecraft/world/entity/EquipmentSlot;)Lnet/minecraft/world/item/ItemStack;"))
   private static ItemStack ai$jets(AbstractClientPlayer p, EquipmentSlot slot) {
      return Jets.piece(p, slot, p.getItemBySlot(slot));
   }
}
