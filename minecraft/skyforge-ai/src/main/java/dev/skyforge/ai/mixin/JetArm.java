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

   /** Their own sleeve belongs on that arm too. */
   @Redirect(method = "renderArm", at = @At(value = "INVOKE", ordinal = 0, target = "Lnet/minecraft/client/model/geom/ModelPart;render(Lcom/mojang/blaze3d/vertex/PoseStack;Lcom/mojang/blaze3d/vertex/VertexConsumer;II)V"))
   private static void ai$sleeve(net.minecraft.client.model.geom.ModelPart bare, com.mojang.blaze3d.vertex.PoseStack pose, com.mojang.blaze3d.vertex.VertexConsumer vc, int light, int overlay,
      net.neoforged.neoforge.client.event.RenderArmEvent e) {
      bare.render(pose, vc, light, overlay);
      if (net.minecraft.client.Minecraft.getInstance().getEntityRenderDispatcher().getRenderer(e.getPlayer()) instanceof net.minecraft.client.renderer.entity.LivingEntityRenderer<?, ?> r
         && r.getModel() instanceof net.minecraft.client.model.PlayerModel<?> skin && (bare == skin.rightArm || bare == skin.leftArm)) {
         boolean right = bare == skin.rightArm;
         if (e.getPlayer().isModelPartShown(right ? net.minecraft.world.entity.player.PlayerModelPart.RIGHT_SLEEVE : net.minecraft.world.entity.player.PlayerModelPart.LEFT_SLEEVE)) {
            var sleeve = right ? skin.rightSleeve : skin.leftSleeve;
            sleeve.copyFrom(bare);
            sleeve.visible = true;
            sleeve.render(pose, e.getMultiBufferSource().getBuffer(net.minecraft.client.renderer.RenderType.entityTranslucent(e.getPlayer().getSkin().texture())), light, overlay);
         }
      }
   }
}
