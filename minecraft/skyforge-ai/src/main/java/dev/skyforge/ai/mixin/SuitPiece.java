package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.Power;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.core.Holder;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ArmorMaterial;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = SuitArmorItem.class, remap = false)
public abstract class SuitPiece extends ArmorItem {
   @Shadow
   @Final
   public Suit suit;

   private SuitPiece(Holder<ArmorMaterial> material, Type type, Properties props) {
      super(material, type, props);
   }

   @Override
   public Component getName(ItemStack stack) {
      if (Forge.slot(suit) < 0) {
         return super.getName(stack);
      }
      String part = getType().getName();
      return Component.literal(suit.displayName + " " + Character.toUpperCase(part.charAt(0)) + part.substring(1));
   }

   @Inject(method = "appendHoverText", at = @At("TAIL"))
   private void ai$lines(ItemStack stack, Item.TooltipContext context, List<Component> lines, TooltipFlag flag, CallbackInfo ci) {
      if (getType() != Type.CHESTPLATE) {
         return;
      }
      Blueprint b = Forge.of(suit);
      if (b != null) {
         if (!b.story.isEmpty()) {
            lines.add(Component.literal(b.story).withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC));
         }
         b.powers.forEach(p -> lines.add(ai$line(p)));
      }
      for (String id : stack.getOrDefault(Forge.FITTED.get(), List.<String>of())) {
         Power p = Forge.mechanics().get(id);
         if (p != null) {
            lines.add(ai$line(p));
         }
      }
      int level = stack.getOrDefault(dev.skyforge.ai.gear.Gear.LEVEL.get(), 0);
      if (level > 0) {
         lines.add(Component.literal("Upgraded to level " + level + " of " + dev.skyforge.ai.gear.Gear.TOP).withStyle(ChatFormatting.GREEN));
      }
      for (var m : dev.skyforge.ai.gear.Gear.in(stack)) {
         lines.add(Component.literal(m.name()).withStyle(ChatFormatting.LIGHT_PURPLE));
      }
      var core = Forge.core(stack);
      if (core != null) {
         lines.add(Component.literal("Seated: " + core.name).withStyle(ChatFormatting.GOLD));
      }
   }

   private static Component ai$line(Power p) {
      return Component.literal(p.name() + " (" + p.when() + ")").withStyle(ChatFormatting.AQUA);
   }
}
