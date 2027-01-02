package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.motion.Motion;
import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The suit is drawn after the body and copies it. Some animation packs move the body while it is being drawn; a flying suit doesn't follow them. */
@Mixin(value = LivingEntityRenderer.class, priority = 3000)
public abstract class HoldPose<T extends LivingEntity, M extends EntityModel<T>> {
   @Shadow
   protected M model;

   /** Once before the body itself is drawn, for the parts of it that show, */
   @Inject(method = "render(Lnet/minecraft/world/entity/LivingEntity;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/renderer/entity/LivingEntityRenderer;getRenderType(Lnet/minecraft/world/entity/LivingEntity;ZZZ)Lnet/minecraft/client/renderer/RenderType;"))
   private void ai$first(T e, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light, CallbackInfo ci) {
      ai$hold(e, yaw, partial, pose, buffers, light, ci);
   }

   /** and once after, for the suit on top of it. */
   @Inject(method = "render(Lnet/minecraft/world/entity/LivingEntity;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At(value = "INVOKE", target = "Ljava/util/List;iterator()Ljava/util/Iterator;"))
   private void ai$hold(T e, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light, CallbackInfo ci) {
      if (e instanceof Player && model instanceof PlayerModel<?> m) {
         Motion.of(e).flight.hold(m);
         dev.skyforge.ai.motion.Still.measure(dev.skyforge.suit.SuitHelper.active(e) != null ? m : null);
      }
   }
}
