package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.forge.Forge;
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
   @org.spongepowered.asm.mixin.Unique
   private static float ai$dark;

   @Inject(method = "render(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/world/entity/LivingEntity;FFFFFF)V", at = @At("HEAD"), cancellable = true)
   private void ai$veiled(PoseStack pose, MultiBufferSource buffers, int light, LivingEntity e, float a, float b, float c, float d, float f, float g, CallbackInfo ci) {
      ai$dark = dev.skyforge.ai.motion.Kit.dark(e);
      if (e.isInvisible() && (dev.skyforge.ai.gear.Stance.shape(e) == dev.skyforge.ai.gear.Stance.Shape.STEALTH || Forge.powers(e).stream().anyMatch(p -> p.effects().contains("veil")))) {
         ci.cancel();
      }
   }

   /** Stealth: the paint goes nearly black. */
   @org.spongepowered.asm.mixin.injection.ModifyVariable(method = "renderModel(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/client/model/Model;ILnet/minecraft/resources/ResourceLocation;)V", at = @At("HEAD"), argsOnly = true, ordinal = 1)
   private int ai$shade(int argb) {
      return ai$dark <= 0 ? argb : dev.skyforge.ai.motion.Kit.shade(argb, ai$dark);
   }
}
