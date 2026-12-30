package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.gear.Gear;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.layers.HumanoidArmorLayer;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The game draws armour on unseen wearers; a cloaked suit must go with them. */
@Mixin(HumanoidArmorLayer.class)
public abstract class Veiled {
   @Inject(method = "render(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/world/entity/LivingEntity;FFFFFF)V", at = @At("HEAD"), cancellable = true)
   private void ai$veiled(PoseStack pose, MultiBufferSource buffers, int light, LivingEntity e, float a, float b, float c, float d, float f, float g, CallbackInfo ci) {
      if (e.isInvisible() && Gear.in(SuitHelper.socket(e)).stream().anyMatch(m -> m.id().equals("shade_module"))) {
         ci.cancel();
      }
   }
}
