package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.motion.Hands;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.client.renderer.ItemInHandRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ItemInHandRenderer.class)
public abstract class OwnHands {
   @Inject(method = "renderArmWithItem", at = @At("HEAD"))
   private void ai$before(AbstractClientPlayer p, float partial, float pitch, InteractionHand hand, float swing, ItemStack stack, float equip, PoseStack pose, MultiBufferSource buffers, int light, CallbackInfo ci) {
      pose.pushPose();
      Hands.move(pose, p, hand, partial);
   }

   @Inject(method = "renderArmWithItem", at = @At("RETURN"))
   private void ai$after(AbstractClientPlayer p, float partial, float pitch, InteractionHand hand, float swing, ItemStack stack, float equip, PoseStack pose, MultiBufferSource buffers, int light, CallbackInfo ci) {
      pose.popPose();
   }

   @ModifyVariable(method = "renderArmWithItem", at = @At("HEAD"), argsOnly = true, ordinal = 2)
   private float ai$swing(float swing, AbstractClientPlayer p, float partial, float pitch, InteractionHand hand) {
      return hand == InteractionHand.MAIN_HAND && Hands.cutting(p) ? 0 : swing;
   }
}
