package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.motion.Jets;
import dev.skyforge.client.SuitRender;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = SuitRender.SuitLayer.class, remap = false)
public abstract class Flames {
   @Inject(method = "render(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/world/entity/LivingEntity;FFFFFF)V", at = @At("HEAD"))
   private void ai$whose(PoseStack pose, net.minecraft.client.renderer.MultiBufferSource buffers, int light, net.minecraft.world.entity.LivingEntity e, float a, float b, float c, float d, float f, float g, CallbackInfo ci) {
      var own = dev.skyforge.ai.forge.Forge.of(dev.skyforge.suit.SuitHelper.active(e));
      Jets.who = e.getId() + 1;
      Jets.count = 0;
      Jets.wearer = e;
      int plasma = dev.skyforge.ai.motion.Downwash.flame(e);
      Jets.flame = plasma >= 0 ? plasma : own == null ? -1 : own.flame;
   }

   /** The flame of a hand starts at the end of that suit's own glove. A palm that points ahead is reaching, not pushing. */
   @Inject(method = "flame", at = @At("HEAD"), cancellable = true)
   private void ai$reach(PoseStack pose, VertexConsumer vc, net.minecraft.client.model.geom.ModelPart part, float x, float y, float throttle, float size, float time, CallbackInfo ci) {
      if (size == 0.6F) {
         if (part.xRot >= -1.5F) {
            var at = dev.skyforge.ai.motion.Palms.end(dev.skyforge.suit.SuitHelper.worn(Jets.wearer, net.minecraft.world.entity.EquipmentSlot.CHEST), Jets.wearer, x > 0);
            pose.pushPose();
            part.translateAndRotate(pose);
            pose.translate(at.x / 16, (at.y - 0.25F) / 16, at.z / 16);
            Jets.plume(pose, vc, throttle, size, time);
            pose.popPose();
         }
         ci.cancel();
      }
   }

   /** A blaster has its own muzzle: the bare palm stays dark behind it. */
   @org.spongepowered.asm.mixin.injection.Redirect(method = "energy", at = @At(value = "INVOKE", target = "Ldev/skyforge/net/PosePayload;firing()Z"))
   private boolean ai$palm(dev.skyforge.net.PosePayload s, PoseStack pose, VertexConsumer vc, net.minecraft.world.entity.LivingEntity e, float time) {
      return s.firing() && dev.skyforge.ai.arms.Guns.of(e) == dev.skyforge.ai.arms.Gun.PALM;
   }

   @Inject(method = "plume", at = @At("HEAD"), cancellable = true)
   private void ai$jet(PoseStack pose, VertexConsumer vc, float throttle, float size, float time, CallbackInfo ci) {
      Jets.plume(pose, vc, throttle, size, time);
      ci.cancel();
   }
}
