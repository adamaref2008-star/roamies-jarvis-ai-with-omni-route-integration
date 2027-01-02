package dev.skyforge.ai.heart;

import dev.skyforge.power.CoreItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ItemStack;
import top.theillusivec4.curios.api.CuriosApi;
import top.theillusivec4.curios.api.type.inventory.IDynamicStackHandler;

/** The jet gloves and jet boots in their own Curios slots: no armour slot needed, and the core in the heart runs them. */
public final class Jets {
   public static final String GLOVES = "jet_gloves", BOOTS = "jet_boots";

   private Jets() {
   }

   private static IDynamicStackHandler slots(LivingEntity e, String id) {
      return CuriosApi.getCuriosInventory(e).flatMap(c -> c.getStacksHandler(id)).map(h -> h.getStacks()).orElse(null);
   }

   /** 1 right, 2 left, 3 both. */
   public static int side(ItemStack s) {
      return s.is(ModContent.RIGHT_PALM) || s.is(ModContent.RIGHT_JET_BOOT) ? 1 : s.is(ModContent.LEFT_PALM) || s.is(ModContent.LEFT_JET_BOOT) ? 2 : 0;
   }

   private static int count(LivingEntity e, String id) {
      IDynamicStackHandler h = slots(e, id);
      int out = 0;
      for (int i = 0; h != null && i < h.getSlots(); i++) {
         out |= side(h.getStackInSlot(i));
      }
      return out;
   }

   /** Which sides are on through Curios. Nothing while a real suit is worn: that one comes first. */
   public static int sides(LivingEntity e, EquipmentSlot slot) {
      if (!(e instanceof Player) || slot != EquipmentSlot.CHEST && slot != EquipmentSlot.FEET || real(e)) {
         return 0;
      }
      return count(e, slot == EquipmentSlot.CHEST ? GLOVES : BOOTS);
   }

   private static boolean real(LivingEntity e) {
      return e.getItemBySlot(EquipmentSlot.CHEST).getItem() instanceof SuitArmorItem || e.getItemBySlot(EquipmentSlot.FEET).getItem() instanceof SuitArmorItem;
   }

   /** Nothing but jets from the Curios slots on. */
   public static boolean only(LivingEntity e) {
      return e instanceof Player && !real(e) && (count(e, GLOVES) | count(e, BOOTS)) != 0;
   }

   public static int tier(LivingEntity e) {
      ItemStack heart = Heart.get(e);
      return heart.getItem() instanceof CoreItem c ? c.tier : heart.getItem() instanceof dev.skyforge.deploy.NovaSeedItem ? 3 : 0;
   }

   /** The piece as it is drawn and read by everything that looks at armour slots. */
   public static ItemStack piece(LivingEntity e, EquipmentSlot slot, ItemStack there) {
      int n = there.getItem() instanceof SuitArmorItem || there.getItem() instanceof dev.skyforge.deploy.NovaSeedItem ? 0 : sides(e, slot);
      if (n == 0) {
         return there;
      }
      ItemStack out = new ItemStack(ModContent.ARMOR.get(Suit.RIG).get(slot == EquipmentSlot.FEET ? ArmorItem.Type.BOOTS : ArmorItem.Type.CHESTPLATE).get());
      out.set(ModContent.SIDES.get(), n);
      return out;
   }

   /** Straps one on. False if there is no room for it there. */
   public static boolean strap(ServerPlayer p, ItemStack held, EquipmentSlot slot) {
      if (real(p)) {
         return false;
      }
      String id = slot == EquipmentSlot.FEET ? BOOTS : GLOVES;
      IDynamicStackHandler h = slots(p, id);
      if (h == null || (count(p, id) & side(held)) != 0) {
         return false;
      }
      for (int i = 0; i < h.getSlots(); i++) {
         if (h.getStackInSlot(i).isEmpty()) {
            h.setStackInSlot(i, held.copyWithCount(1));
            held.consume(1, p);
            int n = Integer.bitCount(count(p, GLOVES)) + Integer.bitCount(count(p, BOOTS));
            PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.8F + n * 0.12F);
            PowerSystem.message(p, (n == 4 ? "All 4 jets on, boost unlocked" : "Jets " + n + " of 4") + (tier(p) > 0 ? "" : ". Now right-click a core to power them"));
            return true;
         }
      }
      return false;
   }

   /** All of them back into the bag. */
   static void off(ServerPlayer p) {
      PowerSystem.setFlying(p, false);
      for (String id : new String[]{GLOVES, BOOTS}) {
         IDynamicStackHandler h = slots(p, id);
         for (int i = 0; h != null && i < h.getSlots(); i++) {
            ItemStack s = h.getStackInSlot(i);
            if (!s.isEmpty()) {
               h.setStackInSlot(i, ItemStack.EMPTY);
               if (!p.getInventory().add(s)) {
                  p.drop(s, false);
               }
            }
         }
      }
      PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 0.8F);
      PowerSystem.message(p, "Jets off");
   }
}
