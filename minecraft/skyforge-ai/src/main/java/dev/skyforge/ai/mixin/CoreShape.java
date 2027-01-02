package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.forge.CoreSpec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.SuitRender;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** A core with a shape of its own is drawn whole, in its frame, and not as a crystal as well. */
@Mixin(value = SuitRender.SuitLayer.class, remap = false)
public abstract class CoreShape {
   @Inject(method = "reactor", at = @At("HEAD"), cancellable = true)
   private void ai$own(PoseStack pose, VertexConsumer vc, ModelPart torso, Suit suit, PosePayload state, LivingEntity e, float time, CallbackInfo ci) {
      CoreSpec c = suit == null || suit == Suit.RIG ? null : Forge.coreSeen(e);
      if (c != null && c.shaped()) {
         ci.cancel();
      }
   }
}
