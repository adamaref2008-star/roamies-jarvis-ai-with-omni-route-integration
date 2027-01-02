package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.CoreSpec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.SuitRender;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;

/** The light in the chest: a designed core's own colour, else a designed suit's glow, else Skyforge's colour for the tier. */
@Mixin(value = SuitRender.SuitLayer.class, remap = false)
public abstract class ChestLight {
   @ModifyConstant(method = "reactor", constant = {@Constant(intValue = 16742928), @Constant(intValue = 9056511), @Constant(intValue = 16762960), @Constant(intValue = 2154608)})
   private int ai$light(int stock, PoseStack pose, VertexConsumer vc, ModelPart torso, Suit suit, PosePayload state, LivingEntity entity, float time) {
      CoreSpec c = Forge.coreSeen(entity);
      Blueprint b = Forge.of(SuitHelper.active(entity));
      return c != null ? c.colour : b != null ? b.glow : stock;
   }

   /** Two of the nano core's four light lines ran down the belly and drew a triangle; they stay behind the core now. */
   @ModifyConstant(method = "/lambda\\$reactor/", constant = @Constant(floatValue = 7.5F))
   private static float ai$short(float y) {
      return 0;
   }
}
